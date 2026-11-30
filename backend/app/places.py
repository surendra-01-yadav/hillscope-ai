"""Locations list and user-defined areas of interest (AOI).

Locations come from real sources only:
* Districts — geoBoundaries ADM2 polygons.
* River sub-basins — HydroBASINS level-7 units, built by dissolving the level-12 catchments that share
  the first 7 Pfafstetter digits (exact, because Pfafstetter coding is hierarchical). HydroBASINS carries
  no river names, so each sub-basin is labelled by its code and the largest GeoNames town inside it.
* Towns — GeoNames cities1000 (CC BY 4.0), points used for navigation only.

An AOI is any polygon (drawn rectangle/polygon, district, sub-basin, or a single catchment). Detection is
fitted on the whole region's catchments (a few catchments cannot define "unusual"); results are then
reported for the catchments that intersect the AOI.
"""
from __future__ import annotations

import io
import json
import uuid
import zipfile

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import mapping, shape
from shapely.validation import make_valid

from .config import HYDROBASINS_LEVEL, PROCESSED_DIR, RAW_DIR, REGIONS
from .data.common import DataUnavailable, download
from .data.vector import districts, region_polygon

EA = "EPSG:6933"
GEONAMES_URL = "https://download.geonames.org/export/dump/cities1000.zip"
AOI_DIR = PROCESSED_DIR / "aoi"
MIN_OVERLAP = 0.2  # a catchment belongs to an AOI if ≥ 20 % of its area lies inside (or it contains the AOI)


def _area_km2(geom) -> float:
    return float(gpd.GeoSeries([geom], crs="EPSG:4326").to_crs(EA).area.iloc[0] / 1e6)


def towns(region: dict) -> gpd.GeoDataFrame:
    cache = PROCESSED_DIR / region["id"] / "towns.parquet"
    if cache.exists():
        return gpd.read_parquet(cache)
    z = download(GEONAMES_URL, RAW_DIR / "geonames" / "cities1000.zip", dataset="geonames",
                 nature="gazetteer (compiled)", version="GeoNames cities1000 (CC BY 4.0)")
    cols = ["geonameid", "name", "asciiname", "alt", "lat", "lon", "fclass", "fcode", "country", "cc2", "a1", "a2", "a3", "a4",
            "population", "elevation", "dem", "tz", "modified"]
    with zipfile.ZipFile(z) as zf:
        df = pd.read_csv(io.BytesIO(zf.read("cities1000.txt")), sep="\t", header=None, names=cols, usecols=range(19),
                         dtype={"a1": str}, quoting=3, low_memory=False)
    df = df[df["country"] == "IN"]
    x0, y0, x1, y1 = region["bbox"]
    df = df[df.lon.between(x0, x1) & df.lat.between(y0, y1)]
    g = gpd.GeoDataFrame(df[["geonameid", "asciiname", "population", "lat", "lon"]].rename(columns={"asciiname": "name"}),
                         geometry=gpd.points_from_xy(df.lon, df.lat), crs="EPSG:4326")
    g = g[g.within(region_polygon(region).geometry.iloc[0])].sort_values("population", ascending=False)
    cache.parent.mkdir(parents=True, exist_ok=True)
    g.to_parquet(cache)
    return g


def subbasins(region: dict) -> gpd.GeoDataFrame:
    cache = PROCESSED_DIR / region["id"] / "subbasins_l7.gpkg"
    if cache.exists():
        return gpd.read_file(cache)
    base = gpd.read_file(PROCESSED_DIR / region["id"] / "base_features.gpkg")
    z = RAW_DIR / "hydrosheds" / f"hybas_as_lev{HYDROBASINS_LEVEL:02d}_v1c.zip"
    with zipfile.ZipFile(z) as zf:
        shp = next(n for n in zf.namelist() if n.endswith(".shp"))
    pf = gpd.read_file(f"zip://{z.as_posix()}!{shp}", bbox=tuple(region["bbox"]), columns=["HYBAS_ID", "PFAF_ID"], ignore_geometry=True)
    pf["catchment_id"] = pf["HYBAS_ID"].astype("int64").astype(str)
    g = base[["catchment_id", "geometry"]].merge(pf[["catchment_id", "PFAF_ID"]], on="catchment_id")
    g["pfaf7"] = g["PFAF_ID"].astype("int64").astype(str).str[:7]
    sb = g.dissolve(by="pfaf7", aggfunc={"catchment_id": "count"}).rename(columns={"catchment_id": "n_catchments"}).reset_index()
    sb = sb[sb["n_catchments"] >= 3].copy()
    sb["geometry"] = sb.geometry.map(make_valid)
    t = towns(region)
    names = []
    for geom in sb.geometry:
        inside = t[t.within(geom)]
        names.append(inside.iloc[0]["name"] if len(inside) else None)
    sb["town"] = names
    sb["area_km2"] = sb.to_crs(EA).area / 1e6
    cache.parent.mkdir(parents=True, exist_ok=True)
    sb.to_file(cache, driver="GPKG")
    return sb


def location_list() -> dict:
    out = {"districts": [], "basins": [], "towns": [], "sources": {
        "districts": "geoBoundaries gbOpen ADM2", "basins": "HydroBASINS level 7 (dissolved from level 12, Pfafstetter)",
        "towns": "GeoNames cities1000 (population ≥ 1000)"}}
    for rid, region in REGIONS.items():
        if not (PROCESSED_DIR / rid / "base_features.gpkg").exists():
            continue
        d = districts(region)
        d_ea = d.to_crs(EA)
        for (_, r), a in zip(d.iterrows(), d_ea.area):
            out["districts"].append({"id": f"{rid}:district:{r['district']}", "name": r["district"], "region": rid,
                                     "region_name": region["name"], "area_km2": round(a / 1e6), "bbox": [round(v, 4) for v in r.geometry.bounds]})
        for _, r in subbasins(region).iterrows():
            label = f"Sub-basin {r['pfaf7']}" + (f" · {r['town']}" if r["town"] else "")
            out["basins"].append({"id": f"{rid}:basin:{r['pfaf7']}", "name": label, "region": rid, "region_name": region["name"],
                                  "area_km2": round(r["area_km2"]), "n_catchments": int(r["n_catchments"]),
                                  "bbox": [round(v, 4) for v in r.geometry.bounds]})
        for _, r in towns(region).head(60).iterrows():
            out["towns"].append({"id": f"{rid}:town:{int(r['geonameid'])}", "name": r["name"], "region": rid,
                                 "region_name": region["name"], "population": int(r["population"]),
                                 "lon": round(float(r["lon"]), 5), "lat": round(float(r["lat"]), 5)})
    out["districts"].sort(key=lambda x: (x["region"], x["name"]))
    out["basins"].sort(key=lambda x: (x["region"], -x["area_km2"]))
    return out


def location_geometry(loc_id: str):
    rid, kind, key = loc_id.split(":", 2)
    region = REGIONS[rid]
    if kind == "district":
        d = districts(region)
        row = d[d["district"] == key]
        if row.empty:
            raise KeyError(loc_id)
        return row.geometry.iloc[0], f"{key} district", "district"
    if kind == "basin":
        sb = subbasins(region)
        row = sb[sb["pfaf7"] == key]
        if row.empty:
            raise KeyError(loc_id)
        t = row["town"].iloc[0]
        return row.geometry.iloc[0], f"Sub-basin {key}" + (f" ({t})" if t else ""), "basin"
    if kind == "catchment":
        g = gpd.read_file(PROCESSED_DIR / rid / "base_features.gpkg")
        row = g[g["catchment_id"] == key]
        if row.empty:
            raise KeyError(loc_id)
        return row.geometry.iloc[0], f"Catchment {key}", "catchment"
    raise KeyError(loc_id)


# ----------------------------------------------------------------------------- AOI
def create_aoi(geometry: dict, name: str | None = None, kind: str = "drawn") -> dict:
    geom = make_valid(shape(geometry))
    if geom.is_empty or geom.geom_type not in ("Polygon", "MultiPolygon", "GeometryCollection"):
        raise ValueError("AOI must be a polygon")
    area = _area_km2(geom)
    if area < 1:
        raise ValueError("AOI is too small (< 1 km²)")
    if area > 60000:
        raise ValueError("AOI is too large (> 60,000 km²); select a valley, district or sub-basin")
    best, best_ov = None, 0.0
    for rid, region in REGIONS.items():
        if not (PROCESSED_DIR / rid / "base_features.gpkg").exists():
            continue
        ov = geom.intersection(region_polygon(region).geometry.iloc[0])
        a = _area_km2(ov) if not ov.is_empty else 0.0
        if a > best_ov:
            best, best_ov = rid, a
    if best is None or best_ov < 0.5:
        raise ValueError("The selected area is outside the data coverage (Uttarakhand and Himachal Pradesh hill catchments).")
    g = gpd.read_file(PROCESSED_DIR / best / "base_features.gpkg")
    ea = g.to_crs(EA)
    aoi_ea = gpd.GeoSeries([geom], crs="EPSG:4326").to_crs(EA).iloc[0]
    inter = ea.geometry.intersection(aoi_ea).area
    frac = inter / ea.area
    contains = ea.geometry.contains(aoi_ea)
    members = g.loc[(frac >= MIN_OVERLAP) | contains, "catchment_id"].tolist()
    if not members:
        raise ValueError("No analysed hill catchment overlaps the selected area (plains below 500 m are excluded).")
    aoi = {"aoi_id": uuid.uuid4().hex[:10], "name": name or f"Drawn area ({round(area)} km²)", "kind": kind,
           "region": best, "region_name": REGIONS[best]["name"], "area_km2": round(area, 1),
           "coverage_fraction": round(best_ov / area, 3), "catchment_ids": members, "n_catchments": len(members),
           "bbox": [round(v, 5) for v in geom.bounds], "geometry": mapping(geom),
           "rule": f"catchments with ≥ {int(MIN_OVERLAP * 100)} % of their area inside the AOI (or containing it)"}
    AOI_DIR.mkdir(parents=True, exist_ok=True)
    (AOI_DIR / f"{aoi['aoi_id']}.json").write_text(json.dumps(aoi), encoding="utf-8")
    return aoi


def load_aoi(aoi_id: str) -> dict:
    p = AOI_DIR / f"{aoi_id}.json"
    if not p.exists() or not aoi_id.isalnum():
        raise KeyError(aoi_id)
    return json.loads(p.read_text(encoding="utf-8"))


def aoi_summary(res: dict, aoi: dict) -> dict:
    """Counts of the run's anomalies inside the AOI (results only; the model is regional)."""
    ids = set(aoi["catchment_ids"])
    recs = [r for r in (res.get("anomaly") or {}).get("records", []) if r["catchment_id"] in ids]
    sev = pd.Series([r["severity"] for r in recs]).value_counts().to_dict()
    flagged = sorted([r for r in recs if r["status"] == "unusual"], key=lambda r: -r["primary_score"])
    return {**{k: v for k, v in aoi.items() if k != "geometry"}, "geometry": aoi["geometry"],
            "n_analysed": len(recs), "counts": {k: int(sev.get(k, 0)) for k in ("normal", "unusual", "high", "extreme", "insufficient")},
            "anomalous_ids": [r["catchment_id"] for r in flagged],
            "note": "The model is fitted on all hill catchments of the region; results shown here are for catchments inside the selected area."}


def aoi_shape(aoi: dict):
    return shape(aoi["geometry"])


__all__ = ["location_list", "location_geometry", "create_aoi", "load_aoi", "aoi_summary", "aoi_shape", "DataUnavailable", "np"]
