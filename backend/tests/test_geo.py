"""Geographic anomaly pipeline: model results ↔ real catchment geometry, raster layers, neighbours, event locations."""
import io
import json

import geopandas as gpd
import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from rasterio.transform import from_origin
from shapely.geometry import Point, shape

from app.layers import _colourise, to_mercator
from app.main import app
from conftest import REAL_DATA, has_real

client = TestClient(app)
client.__enter__()


def test_mercator_reprojection_keeps_resolution_and_corners():
    arr = np.arange(60 * 72, dtype="float32").reshape(60, 72)
    t = from_origin(77.5, 31.5, 0.05, 0.05)
    merc, coords = to_mercator(arr, t)
    assert merc.shape == (60, 72)  # exactly the source pixel count: no upsampling
    (lon0, lat0), _, (lon1, lat1), _ = coords
    assert lon0 == pytest.approx(77.5, abs=1e-4) and lat0 == pytest.approx(31.5, abs=1e-4)
    assert lon1 == pytest.approx(77.5 + 72 * 0.05, abs=0.02) and lat1 == pytest.approx(31.5 - 60 * 0.05, abs=0.02)


def test_colourise_transparent_outside_data():
    a = np.array([[np.nan, 0.0], [0.5, 1.0]], dtype="float32")
    img = Image.open(io.BytesIO(_colourise(a, "YlGnBu", 0, 1))).convert("RGBA")
    px = np.array(img)
    assert px[0, 0, 3] == 0 and px[1, 1, 3] > 0


def test_layer_api_validation():
    assert client.get("/api/layers").status_code == 200
    assert client.get("/api/layers/uttarakhand/not_a_layer/meta").status_code == 404
    assert client.get("/api/layers/atlantis/elevation/meta").status_code == 404
    assert client.get("/api/layers/uttarakhand/settlements/meta").status_code == 422  # needs run_id


# ----------------------------------------------------------------------------- real data
def _latest_run_with_anomaly(region="uttarakhand"):
    runs = []
    for f in (REAL_DATA / "runs").glob("*.json"):
        r = json.loads(f.read_text(encoding="utf-8"))
        if r.get("anomaly") and r["region"]["id"] == region:
            runs.append(r)
    if not runs:
        pytest.skip("no stored run with anomaly detection")
    r = max(runs, key=lambda r: r["created_at"])
    # register the stored result in the (isolated) test database so the API can serve it
    from app.db import Run, SessionLocal, init_db
    init_db()
    with SessionLocal() as s:
        if not s.get(Run, r["run_id"]):
            sel = r["selected"]
            s.add(Run(id=r["run_id"], region=r["region"]["id"], period=r["period"]["id"], feature_set=r["feature_set"]["id"],
                      algorithm=r["algorithm"], params=sel["params"], metrics=sel["metrics"], features=[f["key"] for f in r["features"]],
                      scaling="RobustScaler", dataset_version=r["dataset_version"], n_catchments=len(r["assignments"]),
                      n_clusters=sel["metrics"]["n_clusters"], silhouette=sel["metrics"].get("silhouette"),
                      result_path=str(REAL_DATA / "runs" / f"{r['run_id']}.json"), model_path=r.get("model_path"), duration_s=r["duration_s"]))
            s.commit()
    return r


@pytest.mark.realdata
def test_every_displayed_anomaly_is_a_real_catchment_and_model_result():
    if not has_real("uttarakhand"):
        pytest.skip("real data not cached")
    run = _latest_run_with_anomaly()
    gj = client.get("/api/catchments?region=uttarakhand").json()
    geoms = {f["properties"]["catchment_id"]: shape(f["geometry"]) for f in gj["features"]}
    recs = run["anomaly"]["records"]
    assert {r["catchment_id"] for r in recs} <= set(geoms)  # stable ID join, no orphans
    assert len(recs) == len(run["assignments"])
    flagged = [r for r in recs if r["status"] == "unusual"]
    assert flagged
    for r in flagged:
        poly = geoms[r["catchment_id"]]
        # marker = representative point of the real polygon (inside it, not invented)
        assert poly.buffer(0.003).contains(Point(r["lon"], r["lat"]))
        assert r["flags"][run["anomaly"]["primary"] if run["anomaly"]["primary"] != "peer" else "peer"]
    # scores are the stored model scores; percentiles are consistent with them
    s = np.array([r["primary_score"] for r in recs])
    p = np.array([r["primary_percentile"] for r in recs])
    order = np.lexsort((p, s))  # sort by score, ties by percentile
    assert np.all(np.diff(p[order]) >= -1e-9)


@pytest.mark.realdata
def test_investigation_geometry_is_from_the_real_polygon():
    run = _latest_run_with_anomaly()
    cid = next(r["catchment_id"] for r in run["anomaly"]["records"] if r["status"] == "unusual")
    inv = client.get(f"/api/anomalies/{run['run_id']}/catchments/{cid}").json()
    g = gpd.read_file(REAL_DATA / "uttarakhand" / "base_features.gpkg")
    poly = g[g["catchment_id"] == cid].geometry.iloc[0]
    x0, y0, x1, y1 = poly.bounds
    assert inv["geometry"]["bbox"] == pytest.approx([x0, y0, x1, y1], abs=1e-4)
    assert poly.buffer(0.01).contains(Point(*inv["geometry"]["centroid"]))
    assert inv["geometry"]["area_km2"] == pytest.approx(float(g[g["catchment_id"] == cid]["geom_area_km2"].iloc[0]), rel=0.02)


@pytest.mark.realdata
def test_neighbours_separate_proximity_from_behaviour():
    run = _latest_run_with_anomaly()
    cid = next(r["catchment_id"] for r in run["anomaly"]["records"] if r["status"] == "unusual")
    nb = client.get(f"/api/anomalies/{run['run_id']}/catchments/{cid}/neighbours").json()
    geo, beh = nb["geographic"], nb["behavioural"]
    assert len(geo) == 6 and len(beh) == 6
    assert cid not in {x["catchment_id"] for x in geo + beh}
    d = [x["distance_km"] for x in geo if not x["adjacent"]]
    assert d == sorted(d)
    fd = [x["feature_distance"] for x in beh]
    assert fd == sorted(fd)
    for x in geo:
        assert x["also_behavioural_peer"] == (x["catchment_id"] in {b["catchment_id"] for b in beh})


@pytest.mark.realdata
def test_event_locations_carry_real_coordinates_and_uncertainty():
    ev = client.get("/api/events/locations?region=uttarakhand&start=2001&end=2023").json()
    kinds = {f["properties"]["kind"] for f in ev["features"]}
    assert kinds <= {"ifi", "dfo"} and ev["features"]
    raw = gpd.read_file(REAL_DATA.parent / "raw" / "events" / "dfo_uttarakhand.geojson")
    for f in ev["features"]:
        p = f["properties"]
        assert p["uncertainty_km"] > 0
        if p["kind"] == "dfo":  # coordinates are DFO's own centroid, untouched
            rid = int(p["label"].split()[1])
            row = raw[raw["ID"] == rid].iloc[0]
            assert f["geometry"]["coordinates"] == pytest.approx([row["LONG"], row["LAT"]], abs=1e-4)
        else:
            assert "district" in p["precision"]


@pytest.mark.realdata
def test_raster_layers_native_resolution_and_region_clip():
    if not has_real("uttarakhand", "2001-2020"):
        pytest.skip("real data not cached")
    m = client.get("/api/layers/uttarakhand/rain_mean/meta?period=2001-2020").json()
    assert m["source_pixels"] == [58, 72] and "0.05" in m["resolution"]  # CHIRPS native grid
    assert 300 < m["vmin"] < m["vmax"] < 4000  # mm/yr plausibility
    dem = client.get("/api/layers/uttarakhand/elevation/meta").json()
    assert dem["source_pixels"] == [3480, 4320]  # Copernicus GLO-90 native mosaic
    img = Image.open(io.BytesIO(client.get("/api/layers/uttarakhand/elevation/image").content)).convert("RGBA")
    a = np.array(img)[..., 3]
    assert 0.2 < (a > 0).mean() < 0.95  # clipped to the state outline (transparent outside)
    run = _latest_run_with_anomaly()
    s = client.get(f"/api/layers/uttarakhand/settlements/meta?run_id={run['run_id']}").json()
    assert "not a flood-risk assessment" in s["note"].lower() or "not a flood-risk" in s["note"].lower()
