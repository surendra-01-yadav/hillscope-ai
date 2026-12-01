"""Environmental map layers rendered from the actually acquired datasets.

Each raster layer is computed from the cached source data at its NATIVE resolution, clipped to the
study-region boundary, reprojected (nearest neighbour, same pixel size) to Web Mercator so it
registers exactly on the map, colour-mapped and cached as a PNG. Nothing is interpolated to a
finer resolution than the source, and nothing is derived from catchment-aggregated values.

Pixel-level layers are ENVIRONMENTAL CONTEXT. The anomaly model works on catchment-level features;
these layers do not localise an anomaly inside a catchment.
"""
from __future__ import annotations

import io
import json
import math
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from matplotlib import colormaps
from matplotlib.colors import LinearSegmentedColormap
from PIL import Image
from rasterio.features import rasterize
from rasterio.transform import Affine, from_bounds
from rasterio.warp import Resampling, reproject

from .config import PERIODS, PROCESSED_DIR, RAW_DIR, REGIONS, URLS
from .data import rainfall, vector
from .data.raster import slope_degrees

CACHE = PROCESSED_DIR / "layers"
MERC = "EPSG:3857"
WGS84 = "EPSG:4326"

ELEV_CMAP = LinearSegmentedColormap.from_list("elev", ["#1f4d5a", "#3f7f6e", "#9a9a5b", "#b58552", "#c9b8a8", "#f4f4f4"])
SEV_RGB = {0: (170, 184, 196), 1: (224, 177, 60), 2: (236, 138, 45), 3: (229, 72, 77)}

LAYERS: dict[str, dict] = {
    "rain_mean": {"label": "Mean annual rainfall", "group": "Rainfall", "unit": "mm/yr", "cmap": "YlGnBu", "dataset": "CHIRPS v2.0 daily",
                  "nature": "observed + remotely sensed", "resolution": "0.05° (~5.5 km)", "per_period": True},
    "rain_jjas": {"label": "Monsoon accumulation (JJAS)", "group": "Rainfall", "unit": "mm", "cmap": "YlGnBu", "dataset": "CHIRPS v2.0 daily",
                  "nature": "observed + remotely sensed", "resolution": "0.05° (~5.5 km)", "per_period": True},
    "rain_rx1day": {"label": "Max 1-day rainfall (median of annual maxima)", "group": "Rainfall", "unit": "mm", "cmap": "PuBu",
                    "dataset": "CHIRPS v2.0 daily", "nature": "observed + remotely sensed", "resolution": "0.05° (~5.5 km)", "per_period": True},
    "rain_deviation": {"label": "Annual rainfall deviation", "group": "Rainfall", "unit": "% vs period mean", "cmap": "BrBG", "dataset": "CHIRPS v2.0 daily",
                       "nature": "observed + remotely sensed", "resolution": "0.05° (~5.5 km)", "per_period": True, "per_year": True},
    "elevation": {"label": "Elevation", "group": "Terrain", "unit": "m", "cmap": "elev", "dataset": "Copernicus DEM GLO-90",
                  "nature": "remotely sensed", "resolution": "3 arc-sec (~90 m)"},
    "slope": {"label": "Slope", "group": "Terrain", "unit": "°", "cmap": "magma", "dataset": "Copernicus DEM GLO-90 (derived)",
              "nature": "remotely sensed", "resolution": "3 arc-sec (~90 m)"},
    "hillshade": {"label": "Hillshade", "group": "Terrain", "unit": "", "cmap": "gray", "dataset": "Copernicus DEM GLO-90 (derived)",
                  "nature": "remotely sensed", "resolution": "3 arc-sec (~90 m)"},
    "soil_moisture": {"label": "Soil moisture 0–7 cm (JJAS mean)", "group": "Soil", "unit": "m³/m³", "cmap": "YlGnBu",
                      "dataset": "ERA5-Land (Open-Meteo)", "nature": "model-derived (reanalysis)",
                      "resolution": "0.25° sample cells (only cells sampled by the pipeline, JJAS 2018–2020)"},
    "settlements": {"label": "Built-up areas by catchment anomaly level", "group": "Exposure", "unit": "", "cmap": "severity",
                    "dataset": "ESA WorldCover 2021 (built-up class)", "nature": "remotely sensed",
                    "resolution": "COG overview ~67 m (native 10 m when a catchment is selected)", "needs_run": True},
}


# ----------------------------------------------------------------------------- helpers
def _region_shape(region: dict):
    return vector.region_polygon(region).geometry.iloc[0]


def _mask(region: dict, shape, transform) -> np.ndarray:
    return rasterize([(_region_shape(region), 1)], out_shape=shape, transform=transform, fill=0, dtype="uint8").astype(bool)


def to_mercator(arr: np.ndarray, transform: Affine, resampling=Resampling.nearest, src_nodata=np.nan):
    """Reproject a WGS84 grid to Web Mercator keeping the pixel count (no upsampling)."""
    h, w = arr.shape
    left, top = transform * (0, 0)
    right, bottom = transform * (w, h)
    # Exact source extent and pixel count (no upsampling); rows are re-spaced to Mercator latitude spacing.
    from pyproj import Transformer as _T
    fwd = _T.from_crs(WGS84, MERC, always_xy=True)
    mx0, my0 = fwd.transform(left, top)
    mx1, my1 = fwd.transform(right, bottom)
    dst_t, dw, dh = from_bounds(mx0, my1, mx1, my0, w, h), w, h
    dst = np.full((dh, dw), np.nan if arr.dtype.kind == "f" else 0, dtype=arr.dtype)
    is_float = arr.dtype.kind == "f"
    reproject(arr, dst, src_transform=transform, src_crs=WGS84, dst_transform=dst_t, dst_crs=MERC, resampling=resampling,
              src_nodata=src_nodata if is_float else None, dst_nodata=np.nan if is_float else None)
    # corner coordinates (lon/lat) of the mercator image, as MapLibre image sources expect
    from pyproj import Transformer
    tr = Transformer.from_crs(MERC, WGS84, always_xy=True)
    x0, y0 = dst_t * (0, 0)
    x1, y1 = dst_t * (dw, dh)
    tl, tr_, br, bl = (tr.transform(x0, y0), tr.transform(x1, y0), tr.transform(x1, y1), tr.transform(x0, y1))
    coords = [[round(c[0], 6), round(c[1], 6)] for c in (tl, tr_, br, bl)]
    return dst, coords


def _colourise(arr: np.ndarray, cmap: str, vmin: float, vmax: float, alpha: float = 0.85) -> bytes:
    """Palette-indexed PNG: 255 colour levels + 1 transparent index (lossless w.r.t. the colour ramp, small files)."""
    cm = ELEV_CMAP if cmap == "elev" else colormaps[cmap]
    valid = np.isfinite(arr)
    norm = np.clip((np.where(valid, arr, vmin) - vmin) / ((vmax - vmin) or 1), 0, 1)
    idx = np.where(valid, 1 + np.round(norm * 254).astype(np.uint8), 0).astype(np.uint8)
    pal = (cm(np.linspace(0, 1, 255))[:, :3] * 255).astype(np.uint8)
    palette = [0, 0, 0] + pal.ravel().tolist()
    img = Image.fromarray(idx, "P")
    img.putpalette(palette)
    a = int(alpha * 255)
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True, transparency=bytes([0] + [a] * 255))
    return buf.getvalue()


def _stops(cmap: str, n: int = 6) -> list[str]:
    cm = ELEV_CMAP if cmap == "elev" else colormaps[cmap]
    return ["#%02x%02x%02x" % tuple(int(255 * c) for c in cm(i / (n - 1))[:3]) for i in range(n)]


# ----------------------------------------------------------------------------- sources
def _chirps_grids(region: dict, period: dict) -> dict:
    cache = CACHE / region["id"] / f"chirps_grids_{period['id']}.npz"
    if cache.exists():
        z = np.load(cache)
        return {k: z[k] for k in z.files}
    paths = rainfall.chirps_years(region, period["start"], period["end"])
    da = rainfall._open_chirps(paths)  # T, Y (descending), X
    years = da["T"].dt.year
    annual = da.groupby(years).sum("T", min_count=300)
    jjas = da.where(da["T"].dt.month.isin([6, 7, 8, 9])).groupby(years).sum("T", min_count=100)
    rx1 = da.groupby(years).max("T").median("year")
    xs, ys = da["X"].values, da["Y"].values
    res = float(abs(xs[1] - xs[0]))
    out = {"annual": annual.values.astype("float32"), "years": annual["year"].values,
           "mean": annual.mean("year").values.astype("float32"), "jjas": jjas.mean("year").values.astype("float32"),
           "rx1": rx1.values.astype("float32"),
           "transform": np.array([res, 0, xs[0] - res / 2, 0, -res, ys[0] + res / 2])}
    cache.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(cache, **out)
    return out


def _dem(region: dict):
    with rasterio.open(PROCESSED_DIR / region["id"] / "dem_glo90.tif") as src:
        z = src.read(1).astype("float32")
        z[(z == src.nodata) | (z < -500)] = np.nan
        return z, src.transform


def _hillshade(z: np.ndarray, transform: Affine, az=315.0, alt=45.0) -> np.ndarray:
    rows = np.arange(z.shape[0])
    lat = transform.f + (rows + 0.5) * transform.e
    dy = abs(transform.e) * 111_320.0
    dx = transform.a * 111_320.0 * np.cos(np.radians(lat))[:, None]
    gy, gx = np.gradient(np.nan_to_num(z, nan=np.nanmedian(z)))
    gy, gx = gy / dy, gx / dx
    slope = np.arctan(np.hypot(gx, gy))
    aspect = np.arctan2(-gx, gy)
    a, b = np.radians(360 - az + 90), np.radians(alt)
    hs = np.sin(b) * np.cos(slope) + np.cos(b) * np.sin(slope) * np.cos(a - aspect)
    return np.where(np.isfinite(z), np.clip(hs, 0, 1), np.nan).astype("float32")


def _soil_moisture(region: dict):
    from .features.engineering import build_base
    g, _ = build_base(region)
    pts, _m = rainfall.era5_points(g)
    f = sorted(PROCESSED_DIR.joinpath(region["id"]).glob("era5_features_v2_*.parquet"))
    if not f:
        raise FileNotFoundError("ERA5-Land samples not cached for this region")
    pf = pd.read_parquet(f[-1])
    x0, y0, x1, y1 = region["bbox"]
    d = 0.25
    W, H = int(math.ceil((x1 - x0) / d)) + 1, int(math.ceil((y1 - y0) / d)) + 1
    left, top = math.floor(x0 / d) * d - d / 2, math.ceil(y1 / d) * d + d / 2
    arr = np.full((H, W), np.nan, dtype="float32")
    for i, row in pts.iterrows():
        if i in pf.index:
            c, r = int(round((row.lon - left) / d - 0.5)), int(round((top - row.lat) / d - 0.5))
            if 0 <= r < H and 0 <= c < W:
                arr[r, c] = pf.loc[i, "era5_soil_moisture_mean"]
    return arr, Affine(d, 0, left, 0, -d, top)


def _severity_by_catchment(run: dict) -> dict[str, int]:
    lvl = {"unusual": 1, "high": 2, "extreme": 3}
    return {r["catchment_id"]: lvl.get(r["severity"], 0) for r in (run.get("anomaly") or {}).get("records", [])}


def _settlements_rgba(builtup: np.ndarray, zone_sev: np.ndarray) -> np.ndarray:
    rgba = np.zeros(builtup.shape + (4,), dtype=np.uint8)
    for s, rgb in SEV_RGB.items():
        m = builtup & (zone_sev == s)
        rgba[m] = (*rgb, 235 if s else 150)
    return rgba


# ----------------------------------------------------------------------------- public API
def _crop_to(arr: np.ndarray, t: Affine, geom, margin: float = 0.02):
    """Crop a grid to the AOI bounding box (native pixels kept) and mask outside the AOI polygon."""
    from rasterio.windows import from_bounds as wfb
    x0, y0, x1, y1 = geom.bounds
    win = wfb(x0 - margin, y0 - margin, x1 + margin, y1 + margin, t).round_offsets().round_lengths()
    r0, c0 = max(int(win.row_off), 0), max(int(win.col_off), 0)
    r1, c1 = min(r0 + int(win.height), arr.shape[0]), min(c0 + int(win.width), arr.shape[1])
    if r1 - r0 < 1 or c1 - c0 < 1:
        raise KeyError("AOI does not overlap this layer")
    sub = arr[r0:r1, c0:c1]
    t2 = t * Affine.translation(c0, r0)
    inside = rasterize([(geom, 1)], out_shape=sub.shape, transform=t2, fill=0, dtype="uint8", all_touched=True).astype(bool)
    return np.where(inside, sub, np.nan), t2


def render(region_id: str, layer: str, period_id: str = "2001-2020", year: int | None = None,
           run: dict | None = None, aoi: dict | None = None) -> tuple[bytes, dict]:
    if region_id not in REGIONS or layer not in LAYERS:
        raise KeyError("unknown region or layer")
    spec = LAYERS[layer]
    region, period = REGIONS[region_id], PERIODS[period_id]
    tag = f"{layer}_{period_id if spec.get('per_period') else 'all'}_{year or ''}_{run['run_id'] if run else ''}_{aoi['aoi_id'] if aoi else ''}"
    png_path, meta_path = CACHE / region_id / f"{tag}.png", CACHE / region_id / f"{tag}.json"
    if png_path.exists() and meta_path.exists():
        return png_path.read_bytes(), json.loads(meta_path.read_text(encoding="utf-8"))
    extra: dict = {}
    if layer.startswith("rain_"):
        g = _chirps_grids(region, period)
        t = Affine(*g["transform"])
        if layer == "rain_mean":
            arr = g["mean"]
        elif layer == "rain_jjas":
            arr = g["jjas"]
        elif layer == "rain_rx1day":
            arr = g["rx1"]
        else:
            yrs = [int(y) for y in g["years"]]
            year = year or yrs[-1]
            if year not in yrs:
                raise KeyError(f"year {year} outside period {period_id}")
            arr = (g["annual"][yrs.index(year)] - g["mean"]) / g["mean"] * 100
            extra = {"year": year, "years": yrs}
        arr = np.where(_mask(region, arr.shape, t), arr, np.nan)
    elif layer in ("elevation", "slope", "hillshade"):
        z, t = _dem(region)
        arr = z if layer == "elevation" else slope_degrees(z, t, np.nan).astype("float32") if layer == "slope" else _hillshade(z, t)
        arr = np.where(_mask(region, arr.shape, t), arr, np.nan)
    elif layer == "soil_moisture":
        arr, t = _soil_moisture(region)
    elif layer == "settlements":
        if run is None:
            raise KeyError("settlements layer needs a run_id")
        with rasterio.open(PROCESSED_DIR / region_id / "worldcover_d8.tif") as src:
            lc, t = src.read(1), src.transform
        g = gpd.read_file(PROCESSED_DIR / region_id / "base_features.gpkg")
        sev = _severity_by_catchment(run)
        zone = rasterize(((geom, sev.get(cid, 0) + 1) for geom, cid in zip(g.geometry, g["catchment_id"])),
                         out_shape=lc.shape, transform=t, fill=0, dtype="uint8").astype(np.int16) - 1
        rgba = _settlements_rgba((lc == 50) & (zone >= 0), zone)
        bands = []
        for b in range(4):
            mb, coords = to_mercator(rgba[..., b].astype("uint8"), t, Resampling.nearest, src_nodata=None)
            bands.append(mb)
        buf = io.BytesIO()
        Image.fromarray(np.dstack(bands).astype(np.uint8), "RGBA").save(buf, "PNG", optimize=True)
        meta = _meta(layer, spec, coords, None, None, rgba.shape, extra={"legend": [
            {"label": "In extreme-anomaly catchment", "color": "#e5484d"}, {"label": "In high-anomaly catchment", "color": "#ec8a2d"},
            {"label": "In unusual catchment", "color": "#e0b13c"}, {"label": "In normal catchment", "color": "#aab8c4"}],
            "note": "Exposure context: built-up land inside catchments the model flags as unusual. Not a flood-risk assessment."})
        return _store(png_path, meta_path, buf.getvalue(), meta)
    else:  # pragma: no cover
        raise KeyError(layer)

    if aoi is not None:
        from shapely.geometry import shape as _shape
        arr, t = _crop_to(arr.astype("float32"), t, _shape(aoi["geometry"]))
        extra = {**extra, "clipped_to": aoi["name"]}
    finite = arr[np.isfinite(arr)]
    if layer == "rain_deviation":
        lim = float(np.nanpercentile(np.abs(finite), 98)) if finite.size else 50.0
        vmin, vmax = -lim, lim
    elif layer == "hillshade":
        vmin, vmax = 0.0, 1.0
    else:
        vmin, vmax = (float(np.nanpercentile(finite, 2)), float(np.nanpercentile(finite, 98))) if finite.size else (0.0, 1.0)
    merc, coords = to_mercator(arr.astype("float32"), t)
    png = _colourise(merc, spec["cmap"], vmin, vmax, alpha=0.6 if layer == "hillshade" else 0.85)
    meta = _meta(layer, spec, coords, vmin, vmax, arr.shape, extra)
    return _store(png_path, meta_path, png, meta)


def _meta(layer, spec, coords, vmin, vmax, shape, extra=None) -> dict:
    return {"id": layer, **{k: v for k, v in spec.items() if k not in ("per_period", "per_year", "needs_run")},
            "coordinates": coords, "vmin": vmin, "vmax": vmax,
            "stops": None if spec["cmap"] == "severity" else _stops(spec["cmap"]), "source_pixels": list(shape),
            "scope": "pixel-level environmental context (not used to localise catchment-level anomalies)", **(extra or {})}


def _store(png_path: Path, meta_path: Path, png: bytes, meta: dict):
    png_path.parent.mkdir(parents=True, exist_ok=True)
    png_path.write_bytes(png)
    meta_path.write_text(json.dumps(meta), encoding="utf-8")
    return png, meta


def catchment_settlements(run: dict, catchment_id: str) -> tuple[bytes, dict]:
    """Native-resolution (10 m) WorldCover built-up pixels inside one catchment, read as a COG window."""
    region_id = run["region"]["id"]
    png_path = CACHE / region_id / "catchments" / f"builtup_{catchment_id}_{run['run_id']}.png"
    meta_path = png_path.with_suffix(".json")
    if png_path.exists() and meta_path.exists():
        return png_path.read_bytes(), json.loads(meta_path.read_text(encoding="utf-8"))
    g = gpd.read_file(PROCESSED_DIR / region_id / "base_features.gpkg")
    row = g[g["catchment_id"] == catchment_id]
    if row.empty:
        raise KeyError(catchment_id)
    geom = row.geometry.iloc[0]
    x0, y0, x1, y1 = geom.bounds
    sev = _severity_by_catchment(run).get(catchment_id, 0)
    tile_lat, tile_lon = 3 * math.floor(y0 / 3), 3 * math.floor(x0 / 3)
    tile = f"{'N' if tile_lat >= 0 else 'S'}{abs(tile_lat):02d}{'E' if tile_lon >= 0 else 'W'}{abs(tile_lon):03d}"
    url = URLS["worldcover"].format(tile=tile)
    from rasterio.windows import from_bounds as wfb
    env = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif")
    with rasterio.Env(**env), rasterio.open(f"/vsicurl/{url}") as src:
        win = wfb(x0, y0, x1, y1, src.transform).round_offsets().round_lengths()
        lc = src.read(1, window=win)
        t = src.window_transform(win)
    inside = rasterize([(geom, 1)], out_shape=lc.shape, transform=t, fill=0, dtype="uint8").astype(bool)
    builtup = (lc == 50) & inside
    rgba = np.zeros(lc.shape + (4,), dtype=np.uint8)
    rgba[builtup] = (*SEV_RGB[sev], 255)
    bands = [to_mercator(rgba[..., b], t, Resampling.nearest, src_nodata=None) for b in range(4)]
    coords = bands[0][1]
    buf = io.BytesIO()
    Image.fromarray(np.dstack([b[0] for b in bands]).astype(np.uint8), "RGBA").save(buf, "PNG", optimize=True)
    px_area = 10 * 10  # m² per native pixel (approx. at this latitude)
    meta = {"id": "settlements_native", "label": "Built-up pixels (10 m)", "dataset": "ESA WorldCover 2021 v200 (native 10 m)",
            "nature": "remotely sensed", "coordinates": coords, "catchment_id": catchment_id,
            "builtup_pixels": int(builtup.sum()), "builtup_km2_approx": round(builtup.sum() * px_area / 1e6, 3),
            "builtup_share": round(float(builtup.sum() / max(inside.sum(), 1)), 4),
            "note": "Exposure context only — built-up land within this catchment, not modelled flood risk."}
    from .data.common import record, now_iso
    record(f"worldcover/{tile}#catchment-{catchment_id}", dataset="worldcover", url=url, retrieved_at=now_iso(),
           version="ESA WorldCover 10m 2021 v200", nature="remotely sensed", access="native 10 m COG window")
    return _store(png_path, meta_path, buf.getvalue(), meta)


def rivers_geojson(region_id: str, simplify: float = 0.0015, aoi: dict | None = None) -> dict:
    r = vector.rivers(REGIONS[region_id])
    from shapely.geometry import shape as _shape
    poly = _shape(aoi["geometry"]) if aoi else _region_shape(REGIONS[region_id])
    if aoi:
        r = r.clip(poly)
        simplify = 0.0003
    r = r[r.intersects(poly)].copy()
    r["geometry"] = r.geometry.simplify(simplify, preserve_topology=False)
    r = r[["HYRIV_ID", "ORD_STRA", "UPLAND_SKM", "geometry"]]
    return json.loads(r.to_json(drop_id=True))


def catalogue() -> list[dict]:
    return [{"id": k, **{x: v[x] for x in ("label", "group", "unit", "dataset", "nature", "resolution")},
             "per_year": bool(v.get("per_year")), "needs_run": bool(v.get("needs_run"))} for k, v in LAYERS.items()]


__all__ = ["render", "catchment_settlements", "rivers_geojson", "catalogue", "RAW_DIR"]
