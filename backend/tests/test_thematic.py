"""Thematic masks and the assessment report, on real cached data."""
import io
import time

import geopandas as gpd
import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from shapely.geometry import box, mapping, shape

from app.main import app
from app.reports.assessment import pettitt
from conftest import REAL_DATA, has_real

client = TestClient(app)
client.__enter__()
SMALL = box(78.2, 30.04, 78.4, 30.16)  # Rishikesh valley


def test_pettitt_detects_step_and_ignores_noise():
    rng = np.random.default_rng(0)
    years = list(range(2001, 2021))
    step = np.r_[rng.normal(700, 40, 8), rng.normal(1250, 60, 12)]
    flat = rng.normal(1000, 60, 20)
    r = pettitt(step, years)
    assert r["significant"] and r["change_year"] == 2009 and r["shift_pct"] > 50
    assert not pettitt(flat, years)["significant"]


def test_builtup_layer_requires_area():
    assert client.get("/api/layers/uttarakhand/builtup/meta").status_code == 422


@pytest.mark.realdata
def test_classified_terrain_is_native_and_complete():
    if not has_real("uttarakhand"):
        pytest.skip("real data not cached")
    a = client.post("/api/aoi", json={"geometry": mapping(SMALL), "kind": "rectangle"}).json()
    m = client.get(f"/api/layers/uttarakhand/slope_class/meta?aoi_id={a['aoi_id']}").json()
    assert "90 m" in m["resolution"] and len(m["classes"]) == 5
    assert sum(c["share"] for c in m["classes"]) == pytest.approx(1.0, abs=1e-3)
    img = Image.open(io.BytesIO(client.get(f"/api/layers/uttarakhand/slope_class/image?aoi_id={a['aoi_id']}").content))
    assert img.mode == "P" and img.size[0] == m["source_pixels"][1]


@pytest.mark.realdata
def test_builtup_is_worldcover_and_statistics_are_consistent():
    if not has_real("uttarakhand"):
        pytest.skip("real data not cached")
    a = client.post("/api/aoi", json={"geometry": mapping(SMALL), "kind": "rectangle"}).json()
    m = client.get(f"/api/layers/uttarakhand/builtup/meta?aoi_id={a['aoi_id']}").json()
    assert "WorldCover" in m["dataset"] and m["resolution"].startswith("10 m")
    assert "not individual buildings" in m["note"] or "not building" in m["note"]
    st = m["stats"]
    assert 0 < st["builtup_km2"] < st["aoi_area_km2"]
    assert st["aoi_area_km2"] == pytest.approx(a["area_km2"], rel=0.03)
    # independent recount from the native 10 m COG for the same AOI
    import rasterio
    from rasterio.features import rasterize
    from rasterio.windows import from_bounds
    url = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N30E078_Map.tif"
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"), rasterio.open(f"/vsicurl/{url}") as src:
        win = from_bounds(*SMALL.bounds, src.transform).round_offsets().round_lengths()
        lc = src.read(1, window=win)
        t = src.window_transform(win)
    inside = rasterize([(SMALL, 1)], out_shape=lc.shape, transform=t, fill=0, dtype="uint8").astype(bool)
    lat = t.f + (np.arange(lc.shape[0]) + 0.5) * t.e
    pa = (t.a * 111_320 * np.cos(np.radians(lat)))[:, None] * (abs(t.e) * 110_574) / 1e6
    recount = float((np.broadcast_to(pa, lc.shape)[(lc == 50) & inside]).sum())
    assert st["builtup_km2"] == pytest.approx(recount, rel=0.03)


@pytest.mark.realdata
def test_dfo_extents_are_the_source_geometries():
    raw = REAL_DATA.parent / "raw" / "events" / "dfo_uttarakhand.geojson"
    if not raw.exists():
        pytest.skip("DFO not cached")
    gj = client.get("/api/events/extents?region=uttarakhand").json()
    src = gpd.read_file(raw)
    assert len(gj["features"]) == int(src.geometry.notna().sum())
    for f in gj["features"][:10]:
        rid = int(f["properties"]["event_id"].split("-")[1])
        orig = src[src["ID"] == rid].geometry.iloc[0]
        assert shape(f["geometry"]).symmetric_difference(orig).area / orig.area < 0.02  # simplified, same shape
    assert "not current or modelled flood extent" in gj["note"]


@pytest.mark.realdata
def test_assessment_report_end_to_end():
    if not has_real("uttarakhand", "2001-2020"):
        pytest.skip("real data not cached")
    a = client.post("/api/aoi", json={"geometry": mapping(box(78.0, 30.2, 78.7, 30.7)), "name": "Test valley", "kind": "rectangle"}).json()
    jid = client.post("/api/clustering/run", json={"region": "uttarakhand", "period": "2001-2020", "aoi_id": a["aoi_id"]}).json()["job_id"]
    t0 = time.time()
    while time.time() - t0 < 1500:
        j = client.get(f"/api/jobs/{jid}").json()
        if j["status"] in ("done", "failed"):
            break
        time.sleep(1)
    assert j["status"] == "done", j.get("error")
    run_id = j["result_id"]
    assert client.post("/api/reports/assessment", json={"run_id": run_id, "layers": {"terrain": "bogus"}}).status_code == 422
    r = client.post("/api/reports/assessment", json={"run_id": run_id, "aoi_id": a["aoi_id"],
                                                     "layers": {"anomalies": True, "rivers": True, "builtup": True, "floods": True}})
    assert r.status_code == 201, r.text
    assert r.json()["pages"] == 5
    pdf = client.get(r.json()["url"]).content
    import pymupdf
    doc = pymupdf.open(stream=pdf, filetype="pdf")
    text = " ".join(" ".join(p.get_text() for p in doc).split())  # normalise line wrapping
    res = client.get(f"/api/clustering/results/{run_id}").json()
    n_anom = len(res["aoi"]["anomalous_ids"])
    assert "CATCHMENT BEHAVIOUR ASSESSMENT" in text and "Test valley" in text
    assert f"{n_anom} of {res['aoi']['n_analysed']} catchments" in text
    assert "does not establish that a flash flood will occur" in text
    assert "It does not predict flash floods." in text
    for cid in res["aoi"]["anomalous_ids"][:3]:
        assert cid in text
    assert doc[0].get_images()  # page 1 carries the map image
