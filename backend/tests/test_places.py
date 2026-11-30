"""Locations list, AOI registry and AOI-scoped results (real data where cached)."""
import time

import geopandas as gpd
import pytest
from fastapi.testclient import TestClient
from shapely.geometry import box, mapping, shape

from app.main import app
from conftest import REAL_DATA, has_real

client = TestClient(app)
client.__enter__()


def test_aoi_validation_errors():
    assert client.post("/api/aoi", json={"geometry": {"type": "Point", "coordinates": [78, 30]}}).status_code == 422
    assert client.post("/api/aoi", json={"geometry": mapping(box(70, 20, 70.3, 20.3))}).status_code == 422  # outside coverage
    assert client.post("/api/aoi", json={"geometry": mapping(box(78, 30, 78.001, 30.001))}).status_code == 422  # < 1 km²
    assert client.post("/api/aoi", json={"geometry": {"type": "Polygon", "coordinates": "nonsense"}}).status_code == 422
    assert client.get("/api/aoi/doesnotexist").status_code == 404
    assert client.post("/api/clustering/run", json={"region": "uttarakhand", "aoi_id": "abcdef"}).status_code == 404


@pytest.mark.realdata
def test_locations_are_real_and_resolve_to_geometries():
    if not has_real("uttarakhand"):
        pytest.skip("real data not cached")
    L = client.get("/api/locations").json()
    assert L["districts"] and L["basins"] and L["towns"]
    names = {d["name"] for d in L["districts"]}
    assert {"Dehradun", "Chamoli", "Kullu"} <= names
    assert any(t["name"] == "Dehradun" and 30.2 < t["lat"] < 30.4 for t in L["towns"])
    b = L["basins"][0]
    g = client.get(f"/api/locations/{b['id']}/geometry").json()
    assert shape(g["geometry"]).is_valid and g["bbox"] == pytest.approx(b["bbox"], abs=1e-3)
    assert client.get("/api/locations/uttarakhand:district:Atlantis/geometry").status_code == 404


@pytest.mark.realdata
def test_aoi_membership_uses_real_overlap():
    if not has_real("uttarakhand"):
        pytest.skip("real data not cached")
    aoi_box = box(78.4, 30.2, 78.9, 30.6)
    a = client.post("/api/aoi", json={"geometry": mapping(aoi_box), "kind": "rectangle"}).json()
    assert a["region"] == "uttarakhand" and a["n_catchments"] == len(a["catchment_ids"]) > 0
    g = gpd.read_file(REAL_DATA / "uttarakhand" / "base_features.gpkg").to_crs("EPSG:6933")
    aoi_ea = gpd.GeoSeries([aoi_box], crs="EPSG:4326").to_crs("EPSG:6933").iloc[0]
    frac = g.geometry.intersection(aoi_ea).area / g.area
    expected = set(g.loc[frac >= 0.2, "catchment_id"])
    assert set(a["catchment_ids"]) == expected
    assert a["area_km2"] == pytest.approx(aoi_ea.area / 1e6, rel=0.01)
    # a catchment selected as AOI resolves to exactly itself
    cid = a["catchment_ids"][0]
    geom = client.get(f"/api/locations/uttarakhand:catchment:{cid}/geometry").json()["geometry"]
    one = client.post("/api/aoi", json={"geometry": geom, "kind": "catchment"}).json()
    assert one["catchment_ids"] == [cid]


@pytest.mark.realdata
def test_layers_rivers_events_are_clipped_to_aoi():
    if not has_real("uttarakhand", "2001-2020"):
        pytest.skip("real data not cached")
    aoi_box = box(78.4, 30.2, 78.9, 30.6)
    a = client.post("/api/aoi", json={"geometry": mapping(aoi_box), "kind": "rectangle"}).json()
    m = client.get(f"/api/layers/uttarakhand/elevation/meta?aoi_id={a['aoi_id']}").json()
    full = client.get("/api/layers/uttarakhand/elevation/meta").json()
    assert m["source_pixels"][0] < full["source_pixels"][0] and m["source_pixels"][1] < full["source_pixels"][1]
    assert 0.5 * 0.4 * 1200 ** 2 * 0.8 < m["source_pixels"][0] * m["source_pixels"][1]  # still native 3 arc-sec pixels
    (lon0, lat0), _, (lon1, lat1), _ = m["coordinates"]
    assert lon0 == pytest.approx(78.4, abs=0.03) and lon1 == pytest.approx(78.9, abs=0.03)
    assert lat0 == pytest.approx(30.6, abs=0.03) and lat1 == pytest.approx(30.2, abs=0.03)
    rv = client.get(f"/api/layers/uttarakhand/vector/rivers?aoi_id={a['aoi_id']}").json()
    assert rv["features"] and all(aoi_box.buffer(0.01).contains(shape(f["geometry"])) for f in rv["features"])


@pytest.mark.realdata
def test_aoi_scoped_run_reports_only_aoi_catchments():
    if not has_real("uttarakhand", "2001-2020"):
        pytest.skip("real data not cached")
    a = client.post("/api/aoi", json={"geometry": mapping(box(78.4, 30.2, 78.9, 30.6)), "name": "Test valley", "kind": "rectangle"}).json()
    jid = client.post("/api/clustering/run", json={"region": "himachal", "period": "2001-2020", "aoi_id": a["aoi_id"]}).json()["job_id"]
    t0 = time.time()
    while time.time() - t0 < 1500:
        j = client.get(f"/api/jobs/{jid}").json()
        if j["status"] in ("done", "failed"):
            break
        time.sleep(1)
    assert j["status"] == "done", j.get("error")
    res = client.get(f"/api/clustering/results/{j['result_id']}").json()
    assert res["region"]["id"] == "uttarakhand"  # region comes from the AOI, not the request
    s = res["aoi"]
    assert s["name"] == "Test valley" and s["n_analysed"] == a["n_catchments"]
    assert set(s["anomalous_ids"]) <= set(a["catchment_ids"])
    recs = {r["catchment_id"]: r for r in res["anomaly"]["records"]}
    assert all(recs[c]["status"] == "unusual" for c in s["anomalous_ids"])
    assert sum(s["counts"].values()) == s["n_analysed"]
