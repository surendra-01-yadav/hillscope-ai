"""Real-data assets for the cinematic deck: simplified map geometry (JSON, lon/lat), DEM hillshade and contour
images in the same plate carrée frame, and the genuine assessment-report pages. Nothing synthetic."""
import json
import sys
from pathlib import Path

import fitz  # pymupdf
import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import rasterio  # noqa: E402
from rasterio.enums import Resampling  # noqa: E402
from rasterio.merge import merge  # noqa: E402
from shapely.geometry import shape, mapping  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from app.config import REGIONS  # noqa: E402
from app.data.vector import districts, region_polygon  # noqa: E402

OUT = ROOT / "presentation" / "assets" / "geo"
OUT.mkdir(parents=True, exist_ok=True)
RUN = json.loads((ROOT / "data" / "processed" / "runs" / "8a5abdab583b.json").read_text(encoding="utf-8"))
FRAME = (75.45, 28.55, 81.25, 33.35)  # lon0, lat0, lon1, lat1 of the study-area map


def rings(geom, tol):
    g = geom.simplify(tol, preserve_topology=True)
    polys = [g] if g.geom_type == "Polygon" else list(getattr(g, "geoms", []))
    out = []
    for p in polys:
        if p.geom_type != "Polygon" or p.area < tol * tol * 4:
            continue
        out.append([[round(x, 4), round(y, 4)] for x, y in p.exterior.coords])
    return out


geo = {"frame": FRAME, "states": {}, "catchments": {}, "districts": [], "tehri": {}, "severity": {}}
for rid in ("uttarakhand", "himachal"):
    reg = REGIONS[rid]
    st = region_polygon(reg)
    geo["states"][rid] = rings(st.geometry.union_all(), 0.01)
    g = gpd.read_file(ROOT / "data" / "processed" / rid / "base_features.gpkg")
    geo["catchments"][rid] = [{"id": str(r.catchment_id), "rings": rings(r.geometry, 0.006)} for r in g.itertuples()]
    d = districts(reg)
    for r in d.itertuples():
        geo["districts"].append({"region": rid, "rings": rings(r.geometry, 0.01)})
sev = {r["catchment_id"]: r["severity"] for r in RUN["anomaly"]["records"]}
geo["severity"] = {k: v for k, v in sev.items() if v != "normal"}
aoi = shape(RUN["aoi"]["geometry"])
geo["tehri"] = {"outline": rings(aoi, 0.004), "ids": RUN["aoi"]["catchment_ids"], "bbox": list(aoi.bounds),
                "name": RUN["aoi"]["name"], "area_km2": RUN["aoi"]["area_km2"], "counts": RUN["aoi"]["counts"]}
uk = gpd.read_file(ROOT / "data" / "processed" / "uttarakhand" / "base_features.gpkg")
tc = uk[uk.catchment_id.astype(str).isin(set(map(str, RUN["aoi"]["catchment_ids"])))]
geo["tehri"]["catchments"] = [{"id": str(r.catchment_id), "rings": rings(r.geometry, 0.002),
                               "severity": sev.get(str(r.catchment_id), "normal")} for r in tc.itertuples()]
rv = gpd.read_file(ROOT / "data" / "processed" / "uttarakhand" / "rivers.gpkg")
col = next(c for c in ("ORD_STRA", "ord_stra") if c in rv.columns)
rv = rv[rv[col] >= 5]
geo["rivers_tehri"] = []
for r in rv.itertuples():
    gm = r.geometry
    if not gm.intersects(aoi.buffer(0.05)):
        continue
    gm = gm.intersection(aoi.buffer(0.02)).simplify(0.003)
    for ln in ([gm] if gm.geom_type == "LineString" else list(getattr(gm, "geoms", []))):
        if ln.geom_type == "LineString" and len(ln.coords) > 1:
            geo["rivers_tehri"].append({"order": int(getattr(r, col)), "pts": [[round(x, 4), round(y, 4)] for x, y in ln.coords]})
(OUT / "geo.json").write_text(json.dumps(geo), encoding="utf-8")
print("geometry:", {k: len(v) for k, v in geo["catchments"].items()}, "districts", len(geo["districts"]),
      "tehri catchments", len(geo["tehri"]["catchments"]), "flags", sum(1 for c in geo["tehri"]["catchments"] if c["severity"] != "normal"))

# ---------------------------------------------------------------- DEM mosaic over the map frame
srcs = [rasterio.open(ROOT / "data" / "processed" / r / "dem_glo90.tif") for r in ("uttarakhand", "himachal")]
lon0, lat0, lon1, lat1 = FRAME
res = 0.0035
dem, tr = merge(srcs, bounds=(lon0, lat0, lon1, lat1), res=res, resampling=Resampling.average, nodata=np.nan)
dem = dem[0].astype("float32")
dem[dem < -100] = np.nan
from rasterio.features import rasterize  # noqa: E402
from shapely.ops import unary_union  # noqa: E402
_states = unary_union([region_polygon(REGIONS[r]).geometry.union_all() for r in ("uttarakhand", "himachal")])
_mask = rasterize([(_states, 1)], out_shape=dem.shape, transform=tr, fill=0).astype(bool)
dem[~_mask] = np.nan


def hillshade(z, az=315, alt=40, scale=1.0):
    zf = np.nan_to_num(z, nan=np.nanmin(z))
    dy, dx = np.gradient(zf, res * 111000, res * 111000 * np.cos(np.radians(31)))
    slope = np.pi / 2 - np.arctan(np.hypot(dx, dy) * scale)
    aspect = np.arctan2(-dx, dy)
    a, b = np.radians(az), np.radians(alt)
    hs = np.sin(b) * np.sin(slope) + np.cos(b) * np.cos(slope) * np.cos(a - aspect)
    return np.clip(hs, 0, 1)


hs = hillshade(dem)
valid = ~np.isnan(dem)
h, w = dem.shape
from PIL import Image  # noqa: E402

rgba = np.zeros((h, w, 4), dtype=np.uint8)
elev = np.nan_to_num((dem - 300) / 6500, nan=0).clip(0, 1)
base = np.stack([12 + 40 * elev, 22 + 60 * elev, 34 + 70 * elev], -1)
shade = (0.35 + 0.9 * hs)[..., None]
rgba[..., :3] = np.clip(base * shade + 18 * hs[..., None], 0, 255)
rgba[..., 3] = np.where(valid, 255, 0)
Image.fromarray(rgba).save(OUT / "hillshade_frame.png")
print("hillshade", rgba.shape)

# Tehri crop at higher detail
b = geo["tehri"]["bbox"]
pad = 0.08
tb = (b[0] - pad, b[1] - pad, b[2] + pad, b[3] + pad)
res2 = 0.0011
dem2, _ = merge(srcs, bounds=tb, res=res2, resampling=Resampling.bilinear, nodata=np.nan)
dem2 = dem2[0].astype("float32")
dem2[dem2 < -100] = np.nan
res_bak = res
res = res2
hs2 = hillshade(dem2, scale=1.0)
res = res_bak
e2 = np.nan_to_num((dem2 - 300) / 6500, nan=0).clip(0, 1)
img2 = np.clip(np.stack([10 + 45 * e2, 20 + 62 * e2, 30 + 72 * e2], -1) * (0.3 + 0.95 * hs2)[..., None] + 20 * hs2[..., None], 0, 255)
Image.fromarray(img2.astype(np.uint8)).save(OUT / "hillshade_tehri.png")
geo["tehri"]["image_bounds"] = list(tb)
(OUT / "geo.json").write_text(json.dumps(geo), encoding="utf-8")
print("tehri hillshade", img2.shape)

# ---------------------------------------------------------------- contour line art (background texture)
zc = dem.copy()
for name, color, alpha, lw in (("contours_teal", "#2dd4bf", 0.55, 0.55), ("contours_soft", "#7dd3fc", 0.35, 0.45)):
    fig = plt.figure(figsize=(w / 200, h / 200), dpi=200)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.axis("off")
    levels = np.arange(500, 7000, 400 if name == "contours_teal" else 800)
    ax.contour(np.flipud(zc), levels=levels, colors=color, linewidths=lw, alpha=alpha)
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    fig.savefig(OUT / f"{name}.png", transparent=True, dpi=200)
    plt.close(fig)
print("contours done")

# ---------------------------------------------------------------- genuine assessment report pages
rep = sorted((ROOT / "data" / "reports").glob("assessment_3e2027cad5dc_*.pdf"), key=lambda p: p.stat().st_mtime)[-1]
doc = fitz.open(rep)
for i, page in enumerate(doc):
    page.get_pixmap(dpi=110).save(OUT / f"report_p{i + 1}.png")
print("report pages:", doc.page_count, rep.name)
