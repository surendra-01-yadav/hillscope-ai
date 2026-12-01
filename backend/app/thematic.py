"""Thematic masks for the map and the assessment report (all from cached/acquired source data).

* Classified terrain — Copernicus GLO-90 elevation and slope in fixed classes, native 90 m.
* Built-up land — ESA WorldCover 2021 class 50 for the selected AOI, read from the source COGs at the
  finest resolution that fits a pixel budget (10 m native for valleys, 20–80 m overviews for large basins).
  Built-up pixels inside catchments the model flags as anomalous are distinguished. This is SETTLEMENT
  EXPOSURE to unusual catchment behaviour — not building footprints and not house-level flood risk.
* DFO flood extents — the actual mapped extent polygons of large historical floods (coarse, regional).
"""
from __future__ import annotations

import io
import json
import math

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from PIL import Image
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.windows import from_bounds as wfb
from shapely.geometry import shape

from .config import PROCESSED_DIR, RAW_DIR, URLS
from .data.common import now_iso, record
from .layers import CACHE, _crop_to, _dem, _mask, _store, slope_degrees, to_mercator

ELEV_CLASSES = [(1000, "#5b8a4a", "< 1,000 m"), (2000, "#9fb26a", "1,000–2,000 m"), (3000, "#d2bf86", "2,000–3,000 m"),
                (4000, "#b08a62", "3,000–4,000 m"), (5000, "#8d7f76", "4,000–5,000 m"), (99999, "#f4f4f2", "> 5,000 m")]
SLOPE_CLASSES = [(5, "#1a9850", "0–5°"), (15, "#91cf60", "5–15°"), (25, "#fee08b", "15–25°"), (35, "#fc8d59", "25–35°"), (90, "#d73027", "> 35°")]
BUILT_COLORS = {1: ("#ff2a1f", "Built-up land"), 2: ("#ffb000", "Built-up land inside anomalous catchments")}
WC_RES = 3.0 / 36000  # WorldCover native pixel (deg), ~10 m


def _hex(c: str) -> tuple[int, int, int]:
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def _png_classes(idx: np.ndarray, colors: list[str], alpha: int = 215) -> bytes:
    """idx: 0 = transparent, k = colors[k-1]."""
    img = Image.fromarray(idx.astype(np.uint8), "P")
    pal = [0, 0, 0] + [v for c in colors for v in _hex(c)]
    img.putpalette(pal)
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True, transparency=bytes([0] + [alpha] * len(colors)))
    return buf.getvalue()


def classified_terrain(region: dict, kind: str, aoi: dict | None) -> tuple[bytes, dict]:
    tag = f"{kind}_class_{aoi['aoi_id'] if aoi else 'all'}"
    png_p, meta_p = CACHE / region["id"] / f"{tag}.png", CACHE / region["id"] / f"{tag}.json"
    if png_p.exists() and meta_p.exists():
        return png_p.read_bytes(), json.loads(meta_p.read_text(encoding="utf-8"))
    z, t = _dem(region)
    arr = z if kind == "elevation" else slope_degrees(z, t, np.nan).astype("float32")
    arr = np.where(_mask(region, arr.shape, t), arr, np.nan)
    if aoi:
        arr, t = _crop_to(arr, t, shape(aoi["geometry"]))
    classes = ELEV_CLASSES if kind == "elevation" else SLOPE_CLASSES
    idx = np.zeros(arr.shape, dtype=np.uint8)
    lo = -np.inf
    for k, (hi, _c, _l) in enumerate(classes, 1):
        idx[(arr >= lo) & (arr < hi)] = k
        lo = hi
    merc, coords = to_mercator(idx, t, src_nodata=None)
    valid = idx > 0
    shares = {lab: round(float((idx[valid] == k).mean()), 4) if valid.any() else 0.0 for k, (_h, _c, lab) in enumerate(classes, 1)}
    meta = {"id": f"{kind}_class", "label": "Elevation classes" if kind == "elevation" else "Slope classes", "group": "Terrain",
            "dataset": "Copernicus DEM GLO-90" + ("" if kind == "elevation" else " (slope derived)"), "nature": "remotely sensed",
            "resolution": "3 arc-sec (~90 m), native", "unit": "m" if kind == "elevation" else "°", "coordinates": coords,
            "classes": [{"label": lab, "color": c, "share": shares[lab]} for (_h, c, lab) in classes],
            "source_pixels": list(idx.shape), "vmin": None, "vmax": None, "stops": None,
            "scope": "pixel-level environmental context", **({"clipped_to": aoi["name"]} if aoi else {})}
    return _store(png_p, meta_p, _png_classes(merc, [c for _h, c, _l in classes]), meta)


# ----------------------------------------------------------------------------- built-up (WorldCover)
def _decimation(bbox) -> int:
    x0, y0, x1, y1 = bbox
    n = ((x1 - x0) / WC_RES) * ((y1 - y0) / WC_RES)
    for d in (1, 2, 4, 8, 16):
        if n / (d * d) <= 30e6:
            return d
    return 32


def builtup_grid(aoi: dict) -> tuple[np.ndarray, rasterio.Affine, int]:
    """WorldCover class-50 mask over the AOI bbox (True = built-up), at decimation d of the 10 m native grid."""
    cache = CACHE / aoi["region"] / f"builtup_{aoi['aoi_id']}.npz"
    if cache.exists():
        z = np.load(cache)
        return z["mask"], rasterio.Affine(*z["transform"][:6]), int(z["d"])
    x0, y0, x1, y1 = aoi["bbox"]
    d = _decimation(aoi["bbox"])
    res = WC_RES * d
    W, H = int(math.ceil((x1 - x0) / res)), int(math.ceil((y1 - y0) / res))
    t = from_origin(x0, y1, res, res)
    out = np.zeros((H, W), dtype=bool)
    env = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif", GDAL_HTTP_MAX_RETRY="4", GDAL_HTTP_RETRY_DELAY="3")
    for lat in range(3 * math.floor(y0 / 3), 3 * math.ceil(y1 / 3), 3):
        for lon in range(3 * math.floor(x0 / 3), 3 * math.ceil(x1 / 3), 3):
            bx0, by0, bx1, by1 = max(x0, lon), max(y0, lat), min(x1, lon + 3), min(y1, lat + 3)
            if bx1 <= bx0 or by1 <= by0:
                continue
            tile = f"{'N' if lat >= 0 else 'S'}{abs(lat):02d}{'E' if lon >= 0 else 'W'}{abs(lon):03d}"
            url = URLS["worldcover"].format(tile=tile)
            with rasterio.Env(**env), rasterio.open(f"/vsicurl/{url}") as src:
                win = wfb(bx0, by0, bx1, by1, src.transform).round_offsets().round_lengths()
                c0, r0 = int(round((bx0 - x0) / res)), int(round((y1 - by1) / res))
                h, w = max(1, int(round((by1 - by0) / res))), max(1, int(round((bx1 - bx0) / res)))
                h, w = min(h, H - r0), min(w, W - c0)
                a = src.read(1, window=win, out_shape=(h, w))
                out[r0:r0 + h, c0:c0 + w] = a == 50
            record(f"worldcover/{tile}#aoi-{aoi['aoi_id']}", dataset="worldcover", url=url, retrieved_at=now_iso(),
                   version="ESA WorldCover 10m 2021 v200", nature="remotely sensed", access=f"COG window, decimation {d} ({10 * d} m)")
    cache.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(cache, mask=out, transform=np.array(list(t)[:6]), d=d)
    return out, t, d


def _pixel_area_km2(t: rasterio.Affine, rows: int) -> np.ndarray:
    lat = t.f + (np.arange(rows) + 0.5) * t.e
    return (abs(t.a) * 111_320 * np.cos(np.radians(lat))) * (abs(t.e) * 110_574) / 1e6


def builtup_assessment(aoi: dict, anomalous_ids: list[str] | None = None) -> dict:
    """Built-up area statistics inside the AOI and inside each AOI catchment (km² and share)."""
    mask, t, d = builtup_grid(aoi)
    geom = shape(aoi["geometry"])
    inside = rasterize([(geom, 1)], out_shape=mask.shape, transform=t, fill=0, dtype="uint8").astype(bool)
    g = gpd.read_file(PROCESSED_DIR / aoi["region"] / "base_features.gpkg")
    g = g[g["catchment_id"].isin(aoi["catchment_ids"])].reset_index(drop=True)
    zones = rasterize(((geom_, i + 1) for i, geom_ in enumerate(g.geometry)), out_shape=mask.shape, transform=t, fill=0, dtype="int32")
    pa = np.repeat(_pixel_area_km2(t, mask.shape[0])[:, None], mask.shape[1], axis=1)
    bu = mask & inside
    per = []
    for i, cid in enumerate(g["catchment_id"]):
        z = zones == i + 1
        area = float(pa[z].sum())
        b = float(pa[z & mask].sum())
        per.append({"catchment_id": cid, "area_km2": round(area, 2), "builtup_km2": round(b, 3), "builtup_share": round(b / area, 5) if area else 0.0})
    anom = set(anomalous_ids or [])
    in_anom = float(sum(p["builtup_km2"] for p in per if p["catchment_id"] in anom))
    return {"resolution_m": 10 * d, "aoi_area_km2": round(float(pa[inside].sum()), 1), "builtup_km2": round(float(pa[bu].sum()), 3),
            "builtup_share": round(float(pa[bu].sum() / max(pa[inside].sum(), 1e-9)), 5),
            "builtup_in_anomalous_km2": round(in_anom, 3), "per_catchment": per,
            "note": "ESA WorldCover 2021 built-up class; land cover, not building footprints or flood risk."}


def builtup_layer(aoi: dict, anomalous_ids: list[str] | None, run_id: str | None) -> tuple[bytes, dict]:
    tag = f"builtup_{aoi['aoi_id']}_{run_id or 'none'}"
    png_p, meta_p = CACHE / aoi["region"] / f"{tag}.png", CACHE / aoi["region"] / f"{tag}.json"
    if png_p.exists() and meta_p.exists():
        return png_p.read_bytes(), json.loads(meta_p.read_text(encoding="utf-8"))
    mask, t, d = builtup_grid(aoi)
    inside = rasterize([(shape(aoi["geometry"]), 1)], out_shape=mask.shape, transform=t, fill=0, dtype="uint8").astype(bool)
    idx = np.where(mask & inside, 1, 0).astype(np.uint8)
    if anomalous_ids:
        g = gpd.read_file(PROCESSED_DIR / aoi["region"] / "base_features.gpkg")
        g = g[g["catchment_id"].isin(anomalous_ids)]
        if len(g):
            an = rasterize([(geom, 1) for geom in g.geometry], out_shape=mask.shape, transform=t, fill=0, dtype="uint8").astype(bool)
            idx[(idx == 1) & an] = 2
    merc, coords = to_mercator(idx, t, src_nodata=None)
    stats = builtup_assessment(aoi, anomalous_ids)
    meta = {"id": "builtup", "label": "Built-up land (settlement exposure)", "group": "Settlements", "dataset": "ESA WorldCover 2021 v200, class 50",
            "nature": "remotely sensed", "resolution": f"{10 * d} m ({'native' if d == 1 else f'COG overview ×{d}'})", "unit": "",
            "coordinates": coords, "source_pixels": list(idx.shape), "vmin": None, "vmax": None, "stops": None,
            "classes": [{"label": BUILT_COLORS[k][1], "color": BUILT_COLORS[k][0]} for k in (1, 2)],
            "stats": {k: v for k, v in stats.items() if k != "per_catchment"},
            "note": "Settlement exposure to unusual catchment behaviour — land-cover pixels, not individual buildings or house-level flood risk.",
            "scope": "pixel-level land cover", "clipped_to": aoi["name"]}
    return _store(png_p, meta_p, _png_classes(merc, [BUILT_COLORS[1][0], BUILT_COLORS[2][0]], alpha=235), meta)


# ----------------------------------------------------------------------------- DFO extents
def dfo_extents(region_id: str, aoi: dict | None = None, start: int = 1985, end: int = 2023) -> dict:
    raw = RAW_DIR / "events" / f"dfo_{region_id}.geojson"
    if not raw.exists():
        return {"type": "FeatureCollection", "features": []}
    g = gpd.read_file(raw)
    g = g.set_crs("EPSG:4326", allow_override=True)
    yr = pd.to_datetime(g["BEGAN"], unit="ms", errors="coerce").dt.year
    g = g[(yr >= start) & (yr <= end) & g.geometry.notna()]
    if aoi:
        g = g[g.intersects(shape(aoi["geometry"]))]
    g = g.assign(geometry=g.geometry.simplify(0.01, preserve_topology=True))
    out = gpd.GeoDataFrame({
        "event_id": "DFO-" + g["ID"].astype("Int64").astype(str), "date": pd.to_datetime(g["BEGAN"], unit="ms").dt.strftime("%Y-%m-%d"),
        "end": pd.to_datetime(g["ENDED"], unit="ms").dt.strftime("%Y-%m-%d"), "cause": g["MAINCAUSE"].fillna(""),
        "dead": pd.to_numeric(g["DEAD"], errors="coerce"), "area_km2": pd.to_numeric(g["AREA"], errors="coerce").round(0),
    }, geometry=g.geometry, crs="EPSG:4326")
    gj = json.loads(out.to_json(drop_id=True))
    gj["note"] = ("Mapped extents of large historical flood events (Dartmouth Flood Observatory, regional generalisation). "
                  "They are historical records, not current or modelled flood extent.")
    return gj
