"""HillScope AI — FastAPI application."""
from __future__ import annotations

import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import geopandas as gpd
import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field, field_validator

from . import catalog, jobs
from .config import PERIODS, PROCESSED_DIR, RAW_DIR, REGIONS
from .db import Job, Report, Run, SessionLocal, init_db
from .features.engineering import FEATURE_MAP, FEATURE_SETS, FEATURES
from .ml.algorithms import ALGORITHMS
from .pipeline import STAGES, acquire, persist_run, run_discovery, sanitize

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("hillscope.api")

@asynccontextmanager
async def lifespan(_app):
    init_db()
    jobs.recover_interrupted()
    yield


app = FastAPI(title="HillScope AI", version="1.0.0", lifespan=lifespan,
              description="Unsupervised discovery of hill-catchment behaviour for flash-flood susceptibility analysis.")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


# ------------------------------------------------------------------ schemas
class RegionPeriod(BaseModel):
    region: str
    period: str = "2001-2020"

    @field_validator("region")
    @classmethod
    def _region(cls, v):
        if v not in REGIONS:
            raise ValueError(f"unknown region '{v}'")
        return v

    @field_validator("period")
    @classmethod
    def _period(cls, v):
        if v not in PERIODS:
            raise ValueError(f"unknown period '{v}'")
        return v


class AoiRequest(BaseModel):
    geometry: dict
    name: str | None = Field(None, max_length=120)
    kind: Literal["drawn", "rectangle", "polygon", "district", "basin", "catchment"] = "drawn"


class ClusterRequest(RegionPeriod):
    aoi_id: str | None = Field(None, max_length=16, pattern=r"^[0-9a-f]+$")
    feature_set: str = "behavioural"
    algorithm: Literal["kmeans", "hierarchical", "dbscan", "hdbscan", "gmm", "auto"] = "kmeans"
    anomaly_algorithm: Literal["isolation_forest", "lof"] = "isolation_forest"
    peer_basis: Literal["cluster", "terrain_knn"] = "cluster"

    @field_validator("feature_set")
    @classmethod
    def _fs(cls, v):
        if v not in FEATURE_SETS:
            raise ValueError(f"unknown feature set '{v}'")
        return v


class ReportRequest(BaseModel):
    run_id: str = Field(min_length=6, max_length=32)


class AssessmentRequest(ReportRequest):
    aoi_id: str | None = Field(None, max_length=16, pattern=r"^[0-9a-f]+$")
    layers: dict = Field(default_factory=lambda: {"anomalies": True, "rivers": True, "builtup": True, "floods": True})


class CatchmentReportRequest(ReportRequest):
    catchment_id: str = Field(min_length=3, max_length=20, pattern=r"^[0-9]+$")


# ------------------------------------------------------------------ helpers
def _load_run(run_id: str) -> dict:
    with SessionLocal() as s:
        r = s.get(Run, run_id)
    if not r:
        raise HTTPException(404, f"run '{run_id}' not found")
    p = Path(r.result_path)
    if not p.exists():
        raise HTTPException(410, f"result file for run '{run_id}' is missing")
    return json.loads(p.read_text(encoding="utf-8"))


def _run_meta(r: Run) -> dict:
    return {"run_id": r.id, "region": r.region, "period": r.period, "feature_set": r.feature_set,
            "algorithm": r.algorithm, "algorithm_name": ALGORITHMS.get(r.algorithm, {}).get("name", r.algorithm),
            "params": r.params, "n_clusters": r.n_clusters, "n_catchments": r.n_catchments,
            "silhouette": r.silhouette, "dataset_version": r.dataset_version, "scaling": r.scaling,
            "features": r.features, "duration_s": r.duration_s,
            "anomaly": (r.metrics or {}).get("anomaly"),
            "requested_algorithm": (r.metrics or {}).get("requested_algorithm"),
            "created_at": r.created_at.isoformat() if r.created_at else None}


# ------------------------------------------------------------------ meta
@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/regions")
def regions():
    out = []
    for r in REGIONS.values():
        ready = (PROCESSED_DIR / r["id"] / "base_features.gpkg").exists()
        from .config import RAW_DIR
        cached = [pid for pid, p in PERIODS.items()
                  if all((RAW_DIR / "chirps" / r["id"] / f"chirps_v2_daily_p05_{y}.nc").exists() for y in range(p["start"], p["end"] + 1))]
        out.append({**r, "prepared": ready, "periods_cached": cached,
                    "periods_ready": [p for p in PERIODS if (PROCESSED_DIR / r["id"] / f"features_{p}.gpkg").exists()]})
    return {"regions": out, "periods": list(PERIODS.values()), "feature_sets": list(FEATURE_SETS.values())}


@app.get("/api/clustering/algorithms")
def algorithms():
    return {"algorithms": list(ALGORITHMS.values()) + [
        {"id": "auto", "name": "Auto-select", "family": "meta",
         "purpose": "Runs all five and picks the most defensible by internal criteria only."}]}


@app.get("/api/features")
def features():
    return {"features": [vars(f) for f in FEATURES], "feature_sets": list(FEATURE_SETS.values())}


@app.get("/api/datasets/status")
def datasets_status(region: str | None = None):
    if region and region not in REGIONS:
        raise HTTPException(404, "unknown region")
    return {"datasets": catalog.status(region)}


# ------------------------------------------------------------------ catchments
_geo_cache: dict[str, dict] = {}


@app.get("/api/catchments")
def catchments(region: str, simplify: float = Query(0.002, ge=0, le=0.05)):
    if region not in REGIONS:
        raise HTTPException(404, "unknown region")
    key = f"{region}:{simplify}"
    if key in _geo_cache:
        return _geo_cache[key]
    p = PROCESSED_DIR / region / "base_features.gpkg"
    if not p.exists():
        raise HTTPException(409, "Region not prepared yet — run data acquisition first (POST /api/data/acquire).")
    g = gpd.read_file(p)
    cols = ["catchment_id", "area_km2", "elev_mean", "elev_min", "elev_max", "slope_mean", "melton",
            "lc_tree", "lc_bare_snow", "drainage_density", "UP_AREA", "ORDER"]
    g = g[[c for c in cols if c in g.columns] + ["geometry"]].copy()
    g["geometry"] = g.geometry.simplify(simplify, preserve_topology=True)
    for c in g.columns:
        if c not in ("geometry", "catchment_id"):
            g[c] = g[c].astype(float).round(3)
    gj = sanitize(json.loads(g.to_json(drop_id=True)))
    gj["bbox"] = list(map(float, g.total_bounds))
    _geo_cache[key] = gj
    return gj


@app.get("/api/catchments/{catchment_id}")
def catchment_detail(catchment_id: str, region: str, period: str = "2001-2020", run_id: str | None = None):
    if region not in REGIONS or period not in PERIODS:
        raise HTTPException(404, "unknown region or period")
    p = PROCESSED_DIR / region / f"features_{period}.gpkg"
    if not p.exists():
        p = PROCESSED_DIR / region / "base_features.gpkg"
    if not p.exists():
        raise HTTPException(409, "Region not prepared")
    g = gpd.read_file(p)
    row = g[g["catchment_id"] == catchment_id]
    if row.empty:
        raise HTTPException(404, f"catchment {catchment_id} not found in {region}")
    rec = row.drop(columns="geometry").iloc[0].to_dict()
    feats = []
    for k, v in rec.items():
        if k in FEATURE_MAP and v is not None and not (isinstance(v, float) and np.isnan(v)):
            pct = float((g[k] <= v).mean())
            f = FEATURE_MAP[k]
            feats.append({**vars(f), "value": round(float(v), 4), "percentile": round(pct, 3)})
    out = {"catchment_id": catchment_id, "region": region, "period": period, "features": feats,
           "centroid": list(row.geometry.iloc[0].representative_point().coords[0])}
    if run_id:
        res = _load_run(run_id)
        a = next((x for x in res["assignments"] if x["catchment_id"] == catchment_id), None)
        if a:
            prof = next((p for p in res["profiles"] if p["cluster"] == a["cluster"]), None)
            out["assignment"] = {**a, "profile_name": prof["name"] if prof else None,
                                 "profile_summary": prof["summary"] if prof else None}
            counts = res["validation"]["windows"].get("concurrent", {}).get("all", {}).get("counts")
            idx = res["assignments"].index(a)
            out["recorded_events_concurrent"] = counts[idx] if counts else None
    return sanitize(out)


@app.get("/api/events")
def events(region: str, precision: str = "district,regional,state-wide"):
    if region not in REGIONS:
        raise HTTPException(404, "unknown region")
    p = PROCESSED_DIR / region / "events.parquet"
    if not p.exists():
        raise HTTPException(409, "Events not acquired yet")
    e = gpd.read_parquet(p)
    e = e[e["spatial_precision"].isin(precision.split(",")) & e.geometry.notna()].copy()
    e["geometry"] = e.geometry.simplify(0.01, preserve_topology=True)
    e["start_date"] = e["start_date"].astype(str)
    e["end_date"] = e["end_date"].astype(str)
    e["year"] = e["start_date"].str[:4]
    pts = e.copy()
    pts["geometry"] = e.geometry.representative_point()
    keep = ["event_id", "source", "start_date", "end_date", "year", "cause", "flash_type", "districts",
            "description", "spatial_precision", "source_confidence", "fatalities", "geometry"]
    return {"footprints": sanitize(json.loads(e[keep].to_json(drop_id=True))),
            "points": sanitize(json.loads(pts[keep].to_json(drop_id=True)))}


@app.get("/api/events/districts")
def events_by_district(region: str, start: int = 2001, end: int = 2023, flash_only: bool = False):
    """District-located IFI event counts as map points (district representative point)."""
    if region not in REGIONS:
        raise HTTPException(404, "unknown region")
    p = PROCESSED_DIR / region / "events.parquet"
    if not p.exists():
        raise HTTPException(409, "Events not acquired yet")
    from .data.vector import districts as get_districts
    from .validation.historical import filter_events
    e = filter_events(gpd.read_parquet(p), start, end, flash_only=flash_only, precisions=("district",))
    d = get_districts(REGIONS[region])
    feats = []
    for _, row in d.iterrows():
        mine = e[e["districts"].str.split(", ").map(lambda xs, n=row["district"]: n in xs)]
        if len(mine):
            pt = row.geometry.representative_point()
            feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [pt.x, pt.y]},
                          "properties": {"district": row["district"], "count": int(len(mine)),
                                         "flash": int(mine["flash_type"].astype(bool).sum())}})
    return {"type": "FeatureCollection", "features": feats}


# ------------------------------------------------------------------ jobs
@app.post("/api/data/acquire", status_code=202)
def data_acquire(req: RegionPeriod):
    region, period = REGIONS[req.region], PERIODS[req.period]

    def work(ctx):
        acquire(region, period, ctx.progress)
        from .features.engineering import build_base
        build_base(region, lambda m: ctx.progress("prepare", m))
        return None

    jid = jobs.submit("acquire", req.model_dump(), STAGES[:2], work)
    return {"job_id": jid}


@app.post("/api/features/extract", status_code=202)
def features_extract(req: RegionPeriod):
    region, period = REGIONS[req.region], PERIODS[req.period]

    def work(ctx):
        from .features.engineering import build_features
        acquire(region, period, ctx.progress)
        build_features(region, period, lambda m: ctx.progress("features", m))
        return None

    jid = jobs.submit("features", req.model_dump(), STAGES[:3], work)
    return {"job_id": jid}


@app.post("/api/clustering/run", status_code=202)
def clustering_run(req: ClusterRequest):
    from . import places
    aoi = None
    if req.aoi_id:
        try:
            aoi = places.load_aoi(req.aoi_id)
        except KeyError as e:
            raise HTTPException(404, "unknown AOI") from e
    region = aoi["region"] if aoi else req.region

    def work(ctx):
        res = run_discovery(region, req.period, req.feature_set, req.algorithm, ctx.progress,
                            anomaly_algorithm=req.anomaly_algorithm, peer_basis=req.peer_basis)
        if aoi:
            res["aoi"] = sanitize(places.aoi_summary(res, aoi))
            ctx.progress("profiles", f"{res['aoi']['n_analysed']} catchments in '{aoi['name']}', "
                                     f"{len(res['aoi']['anomalous_ids'])} anomalous (model fitted on all {len(res['assignments'])} region catchments)")
        return persist_run(res, req.feature_set, ctx.finish_all())

    jid = jobs.submit("clustering", {**req.model_dump(), "region": region}, STAGES, work)
    return {"job_id": jid}


@app.get("/api/jobs/{job_id}")
def job_status(job_id: str):
    with SessionLocal() as s:
        j = s.get(Job, job_id)
        if not j:
            raise HTTPException(404, "job not found")
        return jobs.job_dict(j)


# ------------------------------------------------------------------ results
@app.get("/api/clustering/results/{run_id}")
def clustering_result(run_id: str):
    return _load_run(run_id)


@app.get("/api/clusters/{cluster_id}")
def cluster_detail(cluster_id: int, run_id: str):
    res = _load_run(run_id)
    prof = next((p for p in res["profiles"] if p["cluster"] == cluster_id), None)
    if prof is None:
        raise HTTPException(404, f"cluster {cluster_id} not in run {run_id}")
    members = [a["catchment_id"] for a in res["assignments"] if a["cluster"] == cluster_id]
    val = {}
    for w, d in res["validation"]["windows"].items():
        val[w] = {t: next((g for g in d[t]["clusters"]["groups"] if g["group"] == cluster_id), None) for t in ("all", "flash")}
    return {"run_id": run_id, "profile": prof, "members": members, "validation": val}


@app.get("/api/validation/historical")
def validation_historical(run_id: str, window: Literal["concurrent", "out_of_period"] = "concurrent",
                          event_type: Literal["all", "flash"] = "all"):
    res = _load_run(run_id)
    w = res["validation"]["windows"].get(window)
    if not w:
        raise HTTPException(404, f"window {window} not available for this period")
    d = {k: v for k, v in w[event_type].items() if k != "counts"}
    return {"run_id": run_id, "window": window, "years": w["years"], "event_type": event_type, **d,
            "notes": res["validation"]["notes"]}


@app.get("/api/validation/baseline")
def validation_baseline(run_id: str):
    res = _load_run(run_id)
    w = res["validation"]["windows"]
    assoc = {win: {t: {"clusters": w[win][t]["clusters"]["epsilon_squared"],
                       "baseline": w[win][t]["baseline"]["epsilon_squared"],
                       "baseline_same_k": w[win][t]["baseline_same_k"]["epsilon_squared"]}
                   for t in ("all", "flash")} for win in w}
    return {"run_id": run_id, "bands": res["baseline"]["bands"],
            "internal": {"clusters": res["selected"]["metrics"], "baseline": res["baseline"]["metrics"],
                         "baseline_same_k": res["baseline"]["same_k_metrics"]},
            "event_association": assoc}


@app.get("/api/experiments")
def experiments(region: str | None = None, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100)):
    with SessionLocal() as s:
        q = s.query(Run)
        if region:
            q = q.filter(Run.region == region)
        total = q.count()
        rows = q.order_by(Run.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {"total": total, "page": page, "page_size": page_size, "items": [_run_meta(r) for r in rows]}


# ------------------------------------------------------------------ anomalies
def _anomaly(res: dict) -> dict:
    a = res.get("anomaly")
    if not a:
        raise HTTPException(409, "This run predates anomaly detection - run detection again to compute anomalies.")
    return a


@app.get("/api/anomaly/algorithms")
def anomaly_algorithms():
    from .ml.anomaly import ANOMALY_ALGORITHMS, PEER_BASES, RULES
    return {"algorithms": list(ANOMALY_ALGORITHMS.values()),
            "peer_bases": [{"id": k, "description": v} for k, v in PEER_BASES.items()], "rules": RULES}


@app.get("/api/anomalies/{run_id}")
def anomalies(run_id: str, status: Literal["all", "unusual", "normal", "insufficient_evidence"] = "all",
              limit: int = Query(1000, ge=1, le=5000)):
    a = _anomaly(_load_run(run_id))
    recs = a["records"] if status == "all" else [r for r in a["records"] if r["status"] == status]
    recs = sorted(recs, key=lambda r: -r["primary_score"])[:limit]
    return {**{k: v for k, v in a.items() if k != "records"}, "records": recs, "run_id": run_id}


def _quantiles(sr, qs):
    return {q: round(float(sr.quantile(x)), 4) for q, x in qs} if len(sr) else None


@app.get("/api/anomalies/{run_id}/catchments/{catchment_id}")
def anomaly_investigation(run_id: str, catchment_id: str):
    """Everything needed to investigate one catchment: anomaly record, peer distribution of every
    feature, behavioural group, and the independent recorded events located in its district."""
    res = _load_run(run_id)
    a = _anomaly(res)
    rec = next((r for r in a["records"] if r["catchment_id"] == catchment_id), None)
    if rec is None:
        raise HTTPException(404, f"catchment {catchment_id} not in run {run_id}")
    region, period = res["region"]["id"], res["period"]["id"]
    g = gpd.read_file(PROCESSED_DIR / region / f"features_{period}.gpkg")
    keys = [f["key"] for f in res["features"]]
    i = int(g.index[g["catchment_id"] == catchment_id][0])
    if rec["peer_cluster"] is not None and rec["peer_basis"] == "cluster":
        lab = {x["catchment_id"]: x["cluster"] for x in res["assignments"]}
        peers = g[(g["catchment_id"].map(lab) == rec["peer_cluster"]) & (g["catchment_id"] != catchment_id)]
    else:
        from .ml.anomaly import KNN_PEERS, TERRAIN_CONTEXT
        ctx = [k for k in TERRAIN_CONTEXT if k in g.columns]
        iqr = (g[ctx].quantile(0.75) - g[ctx].quantile(0.25)).replace(0, 1)
        z = (g[ctx] - g[ctx].median()) / iqr
        d = np.sqrt(((z - z.iloc[i]) ** 2).sum(axis=1))
        peers = g.loc[d.drop(index=i).nsmallest(KNN_PEERS).index]
    pq = (("p10", .1), ("p25", .25), ("median", .5), ("p75", .75), ("p90", .9))
    comparison = []
    for k in keys:
        v, pv, allv = g.at[i, k], peers[k].dropna(), g[k].dropna()
        comparison.append({**vars(FEATURE_MAP[k]), "value": None if pd.isna(v) else round(float(v), 4),
                           "peer": _quantiles(pv, pq),
                           "region": _quantiles(allv, (("p10", .1), ("median", .5), ("p90", .9))),
                           "percentile_in_peers": round(float((pv <= v).mean()), 3) if len(pv) and not pd.isna(v) else None})
    asg = next(x for x in res["assignments"] if x["catchment_id"] == catchment_id)
    prof = next((p for p in res["profiles"] if p["cluster"] == asg["cluster"]), None)
    row = g.iloc[i]
    events = []
    ev_path = PROCESSED_DIR / region / "events.parquet"
    if ev_path.exists():
        e = gpd.read_parquet(ev_path)
        e = e[e.geometry.notna() & (e["spatial_precision"] == "district")]
        hit = e[e.contains(row.geometry.representative_point())].sort_values("start_date", ascending=False)
        events = [{"event_id": x.event_id, "source": x.source, "start_date": str(x.start_date)[:10], "cause": x.cause,
                   "flash_type": bool(x.flash_type), "districts": x.districts} for x in hit.itertuples()]
    basics = {}
    for k in ("elev_mean", "slope_mean", "area_km2", "elev_range", "rain_annual", "rx1day",
              "era5_soil_moisture_mean", "lc_tree", "lc_bare_snow", "tc_kirpich_h", "flashiness_proxy"):
        v = row.get(k)
        basics[k] = None if v is None or pd.isna(v) else round(float(v), 3)
    geom = row.geometry
    ea = gpd.GeoSeries([geom], crs="EPSG:4326").to_crs("EPSG:6933")
    cen = ea.centroid.to_crs("EPSG:4326").iloc[0]
    geometry = {"centroid": [round(cen.x, 5), round(cen.y, 5)],
                "representative_point": [rec["lon"], rec["lat"]],
                "bbox": [round(v, 5) for v in geom.bounds], "area_km2": round(float(ea.area.iloc[0] / 1e6), 2),
                "note": "Marker = representative point guaranteed inside the polygon; the anomaly applies to the whole catchment."}
    return sanitize({
        "geometry": geometry,
        "run_id": run_id, "catchment_id": catchment_id, "region": res["region"]["name"], "period": res["period"],
        "feature_set": res["feature_set"], "coordinates": [rec["lon"], rec["lat"]], "basics": basics,
        "district": asg.get("district"),
        "anomaly": rec, "primary_name": a["primary_name"], "rules": a["rules"], "thresholds": a.get("thresholds"),
        "behaviour_group": {"cluster": asg["cluster"], "name": prof["name"] if prof else None,
                            "summary": prof["summary"] if prof else None, "algorithm": res["algorithm_name"]},
        "peer_count": int(len(peers)), "comparison": comparison, "events": events,
        "evidence_note": "Events are IFI records geolocated to the district containing this catchment; every catchment "
                         "in that district shares them. Co-occurrence is not causation, and absence of records is not "
                         "evidence of safety.",
        "note": a["note"], "dataset_version": res["dataset_version"], "created_at": res["created_at"],
    })


# ------------------------------------------------------------------ neighbours
@app.get("/api/anomalies/{run_id}/catchments/{catchment_id}/neighbours")
def anomaly_neighbours(run_id: str, catchment_id: str, k: int = Query(6, ge=2, le=15)):
    """Two DIFFERENT comparisons, kept separate on purpose:
    geographic neighbours (adjacent / nearest polygons) vs behavioural peers (nearest in scaled feature space)."""
    from .features.preprocessing import preprocess
    res = _load_run(run_id)
    a = _anomaly(res)
    region, period = res["region"]["id"], res["period"]["id"]
    g = gpd.read_file(PROCESSED_DIR / region / f"features_{period}.gpkg")
    ids = g["catchment_id"].tolist()
    if catchment_id not in ids:
        raise HTTPException(404, f"catchment {catchment_id} not in run {run_id}")
    i = ids.index(catchment_id)
    recs = {r["catchment_id"]: r for r in a["records"]}
    asg = {x["catchment_id"]: x["cluster"] for x in res["assignments"]}
    names = {p_["cluster"]: p_["name"] for p_ in res["profiles"]}
    ea = g.to_crs("EPSG:6933")
    cen = ea.centroid
    dist_km = cen.distance(cen.iloc[i]) / 1000.0
    touching = set(np.where(ea.geometry.buffer(50).intersects(ea.geometry.iloc[i]))[0]) - {i}
    geo_idx = sorted(touching, key=lambda j: dist_km.iloc[j])
    if len(geo_idx) < k:
        geo_idx += [j for j in dist_km.sort_values().index[1:] if j not in geo_idx][: k - len(geo_idx)]
    pre = preprocess(g, [f["key"] for f in res["features"]])
    fd = np.linalg.norm(pre.X - pre.X[i], axis=1)
    beh_idx = [int(j) for j in np.argsort(fd)[1:k + 1]]

    def item(j, **extra):
        cid = ids[j]
        r = recs.get(cid, {})
        row = g.iloc[j]
        val = lambda c: None if c not in g.columns or pd.isna(row[c]) else round(float(row[c]), 3)  # noqa: E731
        return {"catchment_id": cid, "cluster": asg.get(cid), "cluster_name": names.get(asg.get(cid)),
                "severity": r.get("severity"), "status": r.get("status"), "score": r.get("primary_score"),
                "lon": r.get("lon"), "lat": r.get("lat"),
                "values": {c: val(c) for c in ("rain_annual", "rx1day", "slope_mean", "elev_mean",
                                                "era5_soil_moisture_mean", "flashiness_proxy")}, **extra}
    beh_set = set(beh_idx)
    geo_set = set(geo_idx[:k])
    return sanitize({
        "run_id": run_id, "catchment_id": catchment_id, "selected": item(i),
        "geographic": [item(j, distance_km=round(float(dist_km.iloc[j]), 2), adjacent=j in touching,
                            also_behavioural_peer=j in beh_set) for j in geo_idx[:k]],
        "behavioural": [item(j, feature_distance=round(float(fd[j]), 3), distance_km=round(float(dist_km.iloc[j]), 1),
                             also_geographic_neighbour=j in geo_set) for j in beh_idx],
        "note": "Geographic neighbours are spatially adjacent or nearest catchments; behavioural peers are the most similar "
                "catchments in the scaled feature space, wherever they are. Proximity does not imply similar behaviour.",
    })


# ------------------------------------------------------------------ environmental layers
@app.get("/api/layers")
def layer_catalogue():
    from . import layers
    return {"layers": layers.catalogue()}


def _aoi_or_none(aoi_id: str | None):
    if not aoi_id:
        return None
    from . import places
    try:
        return places.load_aoi(aoi_id)
    except KeyError as e:
        raise HTTPException(404, "unknown AOI") from e


def _layer(region: str, layer: str, period: str, year: int | None, run_id: str | None, aoi_id: str | None = None):
    from . import layers, thematic
    if region not in REGIONS or period not in PERIODS:
        raise HTTPException(404, "unknown region or period")
    if layer in ("elevation_class", "slope_class"):
        return thematic.classified_terrain(REGIONS[region], layer.split("_")[0], _aoi_or_none(aoi_id))
    if layer == "builtup":
        aoi = _aoi_or_none(aoi_id)
        if aoi is None:
            raise HTTPException(422, "the built-up layer needs a selected area (aoi_id)")
        anomalous = None
        if run_id:
            run = _load_run(run_id)
            if run.get("anomaly") and run["region"]["id"] == aoi["region"]:
                ids = set(aoi["catchment_ids"])
                anomalous = [r["catchment_id"] for r in run["anomaly"]["records"] if r["status"] == "unusual" and r["catchment_id"] in ids]
        try:
            return thematic.builtup_layer(aoi, anomalous, run_id)
        except Exception as e:  # noqa: BLE001 - remote COG read failure is reported, not hidden
            raise HTTPException(503, f"ESA WorldCover could not be read: {e}") from e
    if layer not in layers.LAYERS:
        raise HTTPException(404, f"unknown layer '{layer}'")
    run = _load_run(run_id) if run_id else None
    if layers.LAYERS[layer].get("needs_run") and run is None:
        raise HTTPException(422, f"layer '{layer}' needs run_id")
    try:
        return layers.render(region, layer, period, year, run, _aoi_or_none(aoi_id))
    except KeyError as e:
        raise HTTPException(422, str(e)) from e
    except FileNotFoundError as e:
        raise HTTPException(409, str(e)) from e


@app.get("/api/layers/{region}/{layer}/meta")
def layer_meta(region: str, layer: str, period: str = "2001-2020", year: int | None = None, run_id: str | None = None,
               aoi_id: str | None = None):
    return sanitize(_layer(region, layer, period, year, run_id, aoi_id)[1])


@app.get("/api/layers/{region}/{layer}/image")
def layer_image(region: str, layer: str, period: str = "2001-2020", year: int | None = None, run_id: str | None = None,
                aoi_id: str | None = None):
    png, _ = _layer(region, layer, period, year, run_id, aoi_id)
    return Response(png, media_type="image/png", headers={"Cache-Control": "max-age=3600"})


@app.get("/api/layers/{region}/vector/rivers")
def layer_rivers(region: str, aoi_id: str | None = None):
    from . import layers
    if region not in REGIONS:
        raise HTTPException(404, "unknown region")
    return layers.rivers_geojson(region, aoi=_aoi_or_none(aoi_id))


def _native_settlements(run_id: str, catchment_id: str):
    from . import layers
    run = _load_run(run_id)
    try:
        return layers.catchment_settlements(run, catchment_id)
    except KeyError as e:
        raise HTTPException(404, f"catchment {catchment_id} not found") from e


@app.get("/api/layers/catchment/{run_id}/{catchment_id}/settlements/meta")
def catchment_settlements_meta(run_id: str, catchment_id: str):
    return sanitize(_native_settlements(run_id, catchment_id)[1])


@app.get("/api/layers/catchment/{run_id}/{catchment_id}/settlements/image")
def catchment_settlements_image(run_id: str, catchment_id: str):
    return Response(_native_settlements(run_id, catchment_id)[0], media_type="image/png")


@app.get("/api/events/extents")
def event_extents(region: str, aoi_id: str | None = None):
    """Actual mapped DFO flood-extent polygons (historical, regional generalisation)."""
    from . import thematic
    if region not in REGIONS:
        raise HTTPException(404, "unknown region")
    return sanitize(thematic.dfo_extents(region, _aoi_or_none(aoi_id)))


# ------------------------------------------------------------------ flood event locations
@app.get("/api/events/locations")
def event_locations(region: str, start: int = 2001, end: int = 2023, flash_only: bool = False, aoi_id: str | None = None):
    """Recorded flood events with their REAL spatial precision.
    IFI: geolocated only to districts -> one symbol per district at its representative point, with the
         district's equivalent radius as uncertainty. DFO: centroid of the mapped flood extent, with the
         equivalent radius of the reported affected area as uncertainty."""
    if region not in REGIONS:
        raise HTTPException(404, "unknown region")
    from .data.vector import districts as get_districts
    from .validation.historical import filter_events
    feats = []
    p = PROCESSED_DIR / region / "events.parquet"
    if p.exists():
        e = filter_events(gpd.read_parquet(p), start, end, flash_only=flash_only, precisions=("district",))
        d = get_districts(REGIONS[region])
        d_ea = d.to_crs("EPSG:6933")
        for (_, row), area in zip(d.iterrows(), d_ea.area):
            mine = e[e["districts"].str.split(", ").map(lambda xs, n=row["district"]: n in xs)]
            if not len(mine):
                continue
            pt = row.geometry.representative_point()
            feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(pt.x, 5), round(pt.y, 5)]},
                          "properties": {"kind": "ifi", "label": f"{row['district']} district", "count": int(len(mine)),
                                         "flash": int(mine["flash_type"].astype(bool).sum()),
                                         "uncertainty_km": round(float(np.sqrt(area / np.pi) / 1000), 1),
                                         "precision": "district (symbol at district representative point, not event site)",
                                         "latest": sorted(mine["start_date"].astype(str).str[:10])[-3:]}})
    raw = RAW_DIR / "events" / f"dfo_{region}.geojson"
    if raw.exists():
        dfo = gpd.read_file(raw)
        yr = pd.to_datetime(dfo["BEGAN"], unit="ms", errors="coerce").dt.year
        dfo = dfo[(yr >= start) & (yr <= end)]
        if flash_only:
            dfo = dfo[dfo["MAINCAUSE"].fillna("").str.contains("flash|cloud", case=False)]
        for _, r in dfo.iterrows():
            if pd.isna(r["LAT"]) or pd.isna(r["LONG"]):
                continue
            feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(float(r["LONG"]), 5), round(float(r["LAT"]), 5)]},
                          "properties": {"kind": "dfo", "label": f"DFO {int(r['ID'])}", "count": 1,
                                         "flash": int(bool(pd.notna(r["MAINCAUSE"]) and any(w in str(r["MAINCAUSE"]).lower() for w in ("flash", "cloud")))),
                                         "date": str(pd.to_datetime(r["BEGAN"], unit="ms"))[:10], "cause": r["MAINCAUSE"],
                                         "uncertainty_km": round(float(np.sqrt(max(r["AREA"] or 0, 0) / np.pi)), 1),
                                         "precision": "centroid of mapped large-flood extent (regional)"}})
    aoi = _aoi_or_none(aoi_id)
    if aoi:  # keep events whose documented location area (district / uncertainty radius) overlaps the AOI
        from shapely.geometry import Point
        from shapely.geometry import shape as _shape
        poly = _shape(aoi["geometry"])
        d_geom = {f"{r['district']} district": r.geometry for _, r in get_districts(REGIONS[region]).iterrows()}
        keep = []
        for f in feats:
            p_ = f["properties"]
            area = d_geom.get(p_["label"]) if p_["kind"] == "ifi" else Point(f["geometry"]["coordinates"]).buffer(p_["uncertainty_km"] / 111.0)
            if area is not None and area.intersects(poly):
                keep.append(f)
        feats = keep
    return {"type": "FeatureCollection", "features": feats,
            "note": "Symbols mark recorded events at their documented spatial precision. They are independent of the ML "
                    "anomalies; an anomaly marker does not imply a recorded flood and vice versa."}


# ------------------------------------------------------------------ locations & AOI
@app.get("/api/locations")
def locations():
    from . import places
    return places.location_list()


@app.get("/api/locations/{loc_id}/geometry")
def location_geometry(loc_id: str):
    from shapely.geometry import mapping
    from . import places
    try:
        geom, name, kind = places.location_geometry(loc_id)
    except (KeyError, ValueError) as e:
        raise HTTPException(404, f"unknown location {loc_id}") from e
    return {"id": loc_id, "name": name, "kind": kind, "bbox": [round(v, 5) for v in geom.bounds], "geometry": mapping(geom)}


@app.post("/api/aoi", status_code=201)
def create_aoi(req: AoiRequest):
    from . import places
    try:
        return sanitize(places.create_aoi(req.geometry, req.name, req.kind))
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    except Exception as e:  # noqa: BLE001 - malformed GeoJSON
        raise HTTPException(422, f"invalid geometry: {e}") from e


@app.get("/api/aoi/{aoi_id}")
def get_aoi(aoi_id: str):
    return _aoi_or_none(aoi_id)


# ------------------------------------------------------------------ reports
@app.post("/api/reports/generate", status_code=201)
def report_generate(req: ReportRequest):
    from .reports.pdf import build_report
    res = _load_run(req.run_id)
    rid, path, pages = build_report(res)
    with SessionLocal() as s:
        s.add(Report(id=rid, run_id=req.run_id, path=str(path), pages=pages))
        s.commit()
    return {"report_id": rid, "run_id": req.run_id, "pages": pages, "url": f"/api/reports/{rid}"}


@app.post("/api/reports/assessment", status_code=201)
def report_assessment(req: AssessmentRequest):
    """Map-led A4 assessment report for the selected area (uses the layers visible on the map)."""
    from . import places
    from .reports.assessment import build_assessment
    res = _load_run(req.run_id)
    if not res.get("anomaly"):
        raise HTTPException(409, "This run has no anomaly results.")
    aoi = _aoi_or_none(req.aoi_id) if req.aoi_id else None
    if aoi is None and res.get("aoi"):
        aoi = {k: v for k, v in res["aoi"].items() if k in ("aoi_id", "name", "kind", "region", "region_name", "area_km2",
                                                            "coverage_fraction", "catchment_ids", "n_catchments", "bbox", "geometry", "rule")}
    if aoi is None:
        raise HTTPException(422, "Select an area (aoi_id) for the assessment report.")
    if aoi["region"] != res["region"]["id"]:
        raise HTTPException(422, "The selected area is in a different region from this run.")
    allowed = {"anomalies", "rivers", "builtup", "floods", "rain", "terrain", "year", "rain_opacity", "terrain_opacity"}
    lay = {k: v for k, v in (req.layers or {}).items() if k in allowed}
    if lay.get("rain") not in (None, "rain_mean", "rain_jjas", "rain_rx1day", "rain_deviation"):
        raise HTTPException(422, "invalid rainfall layer")
    if lay.get("terrain") not in (None, "elevation", "slope", "hillshade", "elevation_class", "slope_class"):
        raise HTTPException(422, "invalid terrain layer")
    rid, path, pages = build_assessment(res, aoi, lay)
    with SessionLocal() as s:
        s.add(Report(id=rid, run_id=req.run_id, path=str(path), pages=pages))
        s.commit()
    return {"report_id": rid, "run_id": req.run_id, "pages": pages, "url": f"/api/reports/{rid}", "kind": "assessment"}


@app.post("/api/reports/catchment", status_code=201)
def report_catchment(req: CatchmentReportRequest):
    from .reports.pdf import build_catchment_report
    inv = anomaly_investigation(req.run_id, req.catchment_id)
    rid, path, pages = build_catchment_report(inv)
    with SessionLocal() as s:
        s.add(Report(id=rid, run_id=req.run_id, path=str(path), pages=pages))
        s.commit()
    return {"report_id": rid, "run_id": req.run_id, "pages": pages, "url": f"/api/reports/{rid}"}


@app.get("/api/reports")
def reports_list(run_id: str | None = None):
    with SessionLocal() as s:
        q = s.query(Report)
        if run_id:
            q = q.filter(Report.run_id == run_id)
        rows = q.order_by(Report.created_at.desc()).limit(50).all()
    return {"items": [{"report_id": r.id, "run_id": r.run_id, "pages": r.pages, "url": f"/api/reports/{r.id}",
                       "kind": "catchment" if Path(r.path).name.startswith("catchment_") else "assessment" if Path(r.path).name.startswith("assessment_") else "run",
                       "title": Path(r.path).stem.split("_")[1] if Path(r.path).name.startswith("catchment_") else None,
                       "created_at": r.created_at.isoformat()} for r in rows]}


@app.get("/api/reports/{report_id}")
def report_get(report_id: str):
    with SessionLocal() as s:
        r = s.get(Report, report_id)
    if not r or not Path(r.path).exists():
        raise HTTPException(404, "report not found")
    return FileResponse(r.path, media_type="application/pdf", filename=f"hillscope_report_{r.run_id}.pdf")
