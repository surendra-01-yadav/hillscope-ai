"""Export a read-only static snapshot of real results for hosting the frontend without the backend.

    python -m app.export_static --out ../frontend/public/static

Only runs that were actually computed (and recorded their real stage log) are exported; the
static frontend replays them and states clearly that it is a snapshot.
"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import geopandas as gpd

from .catalog import status as dataset_status
from .config import PERIODS, PROCESSED_DIR, REGIONS
from .features.engineering import FEATURE_MAP, FEATURE_SETS, FEATURES
from .main import algorithms, catchments, events_by_district, regions
from .ml.algorithms import ALGORITHMS
from .pipeline import sanitize


def _dump(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(sanitize(obj), separators=(",", ":")), encoding="utf-8")


def select_runs() -> dict[tuple, dict]:
    """Latest run with a recorded stage log per (region, period, feature_set, requested algorithm)."""
    best: dict[tuple, dict] = {}
    for f in (PROCESSED_DIR / "runs").glob("*.json"):
        r = json.loads(f.read_text(encoding="utf-8"))
        if not r.get("stage_log"):
            continue
        key = (r["region"]["id"], r["period"]["id"], r["feature_set"]["id"], r.get("requested_algorithm") or r["algorithm"])
        if key not in best or r["created_at"] > best[key]["created_at"]:
            best[key] = r
    return best


def safe(loc_id: str) -> str:
    return loc_id.replace(":", "_").replace("/", "_")


def export_interactive(out: Path, runs: dict) -> None:
    """Data behind the map workflow: precomputed areas for every listed location, region-level environmental
    layers, rivers, flood-event symbols and extents, and the investigation / neighbour views for every flagged
    catchment. Everything is produced by the same backend functions the live API uses."""
    from shapely.geometry import mapping

    from . import layers as L
    from . import places
    from .main import _layer, anomaly_investigation, anomaly_neighbours, event_extents, event_locations

    locs = places.location_list()
    _dump(out / "locations.json", locs)
    n_loc = 0
    for group in locs.values() if isinstance(locs, dict) else []:
        items = group if isinstance(group, list) else [x for v in (group.values() if isinstance(group, dict) else []) for x in (v if isinstance(v, list) else [])]
        for it in items:
            lid = it.get("id") if isinstance(it, dict) else None
            if not lid or ":town" in lid:
                continue
            try:
                geom, name, kind = places.location_geometry(lid)
                aoi = places.create_aoi(mapping(geom), name, kind)
            except Exception as e:  # noqa: BLE001 - report and keep going
                print("location skipped", lid, e)
                continue
            _dump(out / "loc" / f"{safe(lid)}.json", {"id": lid, "name": name, "kind": kind,
                                                     "bbox": [round(v, 5) for v in geom.bounds], "geometry": mapping(geom),
                                                     "aoi": aoi})
            n_loc += 1
    print("locations exported:", n_loc)

    _dump(out / "layers.json", {"layers": L.catalogue()})
    for rid in REGIONS:
        for layer in [*L.LAYERS.keys(), "elevation_class", "slope_class"]:
            if layer in L.LAYERS and L.LAYERS[layer].get("needs_run"):
                continue
            try:
                png, meta = _layer(rid, layer, "2001-2020", None, None, None)
            except Exception as e:  # noqa: BLE001
                print("layer skipped", rid, layer, getattr(e, "detail", e))
                continue
            (out / "layers").mkdir(parents=True, exist_ok=True)
            (out / "layers" / f"{rid}_{layer}.png").write_bytes(png)
            _dump(out / "layers" / f"{rid}_{layer}.json", meta)
        _dump(out / f"rivers_{rid}.json", L.rivers_geojson(rid, aoi=None))
        _dump(out / f"eventloc_{rid}.json", event_locations(rid, 2001, 2023, False, None))
        _dump(out / f"extents_{rid}.json", event_extents(rid, None))

    n_inv = 0
    for r in runs.values():
        if not r.get("anomaly"):
            continue
        for rec in r["anomaly"]["records"]:
            if rec["status"] == "normal":
                continue
            cid = rec["catchment_id"]
            _dump(out / "investigations" / r["run_id"] / f"{cid}.json", anomaly_investigation(r["run_id"], cid))
            try:
                _dump(out / "neighbours" / r["run_id"] / f"{cid}.json", anomaly_neighbours(r["run_id"], cid, 6))
            except Exception as e:  # noqa: BLE001
                print("neighbours skipped", cid, e)
            n_inv += 1
    print("investigations exported:", n_inv)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="../frontend/public/static")
    a = ap.parse_args()
    out = Path(a.out)
    if out.exists():
        shutil.rmtree(out)
    runs = select_runs()
    print(f"{len(runs)} runs selected")

    reg = regions()
    for r in reg["regions"]:
        r["periods_cached"] = sorted({k[1] for k in runs if k[0] == r["id"]})
    _dump(out / "regions.json", reg)
    _dump(out / "algorithms.json", algorithms())
    _dump(out / "features_meta.json", {"features": [vars(f) for f in FEATURES], "feature_sets": list(FEATURE_SETS.values())})

    for rid in REGIONS:
        _dump(out / f"catchments_{rid}.json", catchments(rid, 0.002))
        _dump(out / f"datasets_{rid}.json", {"datasets": dataset_status(rid)})
        for pid in PERIODS:
            p = PROCESSED_DIR / rid / f"features_{pid}.gpkg"
            if not p.exists():
                continue
            g = gpd.read_file(p)
            keys = [k for k in FEATURE_MAP if k in g.columns]
            table = {row["catchment_id"]: [None if row[k] != row[k] else round(float(row[k]), 4) for k in keys]
                     for _, row in g[["catchment_id", *keys]].iterrows()}
            cent = {cid: [round(pt.x, 4), round(pt.y, 4)] for cid, pt in zip(g["catchment_id"], g.representative_point())}
            _dump(out / f"features_{rid}_{pid}.json", {"keys": keys, "values": table, "centroids": cent})

    exps, reports = [], []
    from .reports.pdf import build_report
    for key, r in sorted(runs.items()):
        rid = r["run_id"]
        _dump(out / "runs" / f"{rid}.json", r)
        for w in r["validation"]["windows"].values():
            y0, y1 = w["years"]
            for flash in (False, True):
                f = out / f"events_{key[0]}_{y0}_{y1}_{int(flash)}.json"
                if not f.exists():
                    _dump(f, events_by_district(key[0], y0, y1, flash))
        sel = r["selected"]
        exps.append({"run_id": rid, "region": key[0], "period": key[1], "feature_set": key[2],
                     "requested_algorithm": key[3], "algorithm": r["algorithm"],
                     "algorithm_name": ALGORITHMS[r["algorithm"]]["name"], "params": sel["params"],
                     "n_clusters": sel["metrics"]["n_clusters"], "n_catchments": len(r["assignments"]),
                     "silhouette": sel["metrics"].get("silhouette"), "dataset_version": r["dataset_version"],
                     "created_at": r["created_at"], "duration_s": r["duration_s"]})
        _, pdf, pages = build_report(r)
        (out / "reports").mkdir(parents=True, exist_ok=True)
        shutil.copy(pdf, out / "reports" / f"{rid}.pdf")
        reports.append({"report_id": rid, "run_id": rid, "pages": pages, "created_at": r["created_at"]})
        print("exported", *key, rid, flush=True)
    export_interactive(out, runs)
    exps.sort(key=lambda e: e["created_at"], reverse=True)
    _dump(out / "experiments.json", {"total": len(exps), "items": exps})
    _dump(out / "reports.json", {"items": reports})
    total = sum(f.stat().st_size for f in out.rglob("*") if f.is_file())
    print(f"snapshot written to {out} ({total / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
