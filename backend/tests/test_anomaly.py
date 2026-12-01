"""Anomaly engine tests on small constructed matrices (test inputs only) plus API checks."""
import numpy as np
import pandas as pd
import pytest

from app.ml.anomaly import _robust_dev, anomaly_validation, detect, peer_groups

FEATS = ["elev_mean", "slope_mean", "area_km2", "rain_annual", "rx1day", "flashiness_proxy"]


def make_frame(seed=0, n=120):
    rng = np.random.default_rng(seed)
    terrain_a = rng.normal([1500, 25, 120], [80, 2, 10], size=(n // 2, 3))
    terrain_b = rng.normal([3500, 35, 140], [80, 2, 10], size=(n // 2, 3))
    terrain = np.vstack([terrain_a, terrain_b])
    rain = rng.normal([1400, 80, 30], [40, 4, 2], size=(n, 3))
    X = np.hstack([terrain, rain])
    df = pd.DataFrame(X, columns=FEATS)
    df.insert(0, "catchment_id", [str(4120000000 + i) for i in range(n)])
    labels = np.r_[np.zeros(n // 2, int), np.ones(n // 2, int)]
    return df, labels


def scaled(df):
    v = df[FEATS].values.astype(float)
    med = np.median(v, axis=0)
    iqr = np.subtract(*np.percentile(v, [75, 25], axis=0))
    return (v - med) / iqr


def test_global_isolation_forest_flags_extreme_combination():
    df, labels = make_frame()
    df.loc[5, ["rain_annual", "rx1day", "flashiness_proxy"]] = [3000, 220, 90]  # far outside everything
    res = detect(df, scaled(df), FEATS, labels)
    rec = {r["catchment_id"]: r for r in res["records"]}
    r5 = rec[df.catchment_id[5]]
    assert r5["flags"]["isolation_forest"] and r5["status"] == "unusual"
    assert r5["primary_percentile"] == pytest.approx(1.0)
    assert r5["severity"] == "extreme"
    assert {c["feature"] for c in r5["contributors"][:3]} >= {"rx1day", "flashiness_proxy"} or \
        {c["feature"] for c in r5["contributors"][:3]} >= {"rain_annual", "rx1day"}


def test_peer_relative_detects_same_terrain_different_behaviour():
    """Catchment A has the terrain of group 0 but the rapid-response proxy is far above its peers
    while still inside the region-wide range — a peer-relative anomaly."""
    df, labels = make_frame(1)
    df.loc[10, "flashiness_proxy"] = 45  # group-0 peers ~30±2
    res = detect(df, scaled(df), FEATS, labels, peer_basis="terrain_knn")
    r = next(x for x in res["records"] if x["catchment_id"] == df.catchment_id[10])
    assert r["flags"]["peer"] and r["peer_relative"] == "unusual relative to peers"
    top = r["contributors"][0]
    assert top["feature"] == "flashiness_proxy" and top["level"] == "high"
    assert top["peer_median"] == pytest.approx(df.loc[labels == 0, "flashiness_proxy"].drop(10).median(), rel=0.05)
    # terrain features are the peer-defining context, not the deviation targets
    assert r["peer_basis"] == "terrain_knn"


def test_cluster_peers_used_when_large_enough_else_knn():
    df, labels = make_frame(2)
    labels = labels.copy()
    labels[:3] = 7  # a tiny 3-member cluster -> fallback to terrain kNN
    groups = peer_groups(scaled(df), FEATS, labels, "cluster")
    assert groups[0][1] == "terrain_knn"
    assert groups[50][1] == "cluster" and 50 not in groups[50][0]


def test_reproducible_scores():
    df, labels = make_frame(3)
    a = detect(df, scaled(df), FEATS, labels)
    b = detect(df, scaled(df), FEATS, labels)
    assert [r["primary_score"] for r in a["records"]] == [r["primary_score"] for r in b["records"]]
    assert a["counts"] == b["counts"]


def test_score_consistency_and_ranges():
    df, labels = make_frame(4)
    res = detect(df, scaled(df), FEATS, labels, primary="lof")
    recs = res["records"]
    assert res["primary"] == "lof"
    order = sorted(recs, key=lambda r: r["primary_score"])
    pct = [r["primary_percentile"] for r in order]
    assert pct == sorted(pct) and 0 <= pct[0] and pct[-1] <= 1
    for r in recs:
        assert r["flags"]["lof"] == (r["scores"]["lof"] > 1.5)
        assert (r["status"] == "unusual") == r["flags"]["lof"] or r["status"] == "insufficient_evidence"
    assert sum(res["counts"].values()) == len(recs)


def test_missing_features_marked_insufficient_evidence():
    df, labels = make_frame(5)
    df.loc[3, ["rain_annual", "rx1day"]] = np.nan  # 2/6 = 33 % imputed
    X = scaled(df.fillna(df.median(numeric_only=True)))
    res = detect(df, X, FEATS, labels)
    r = next(x for x in res["records"] if x["catchment_id"] == df.catchment_id[3])
    assert r["status"] == "insufficient_evidence" and r["imputed_fraction"] == pytest.approx(0.333, abs=1e-3)
    assert any(c["imputed"] for c in r["contributors"] if c["feature"] in ("rain_annual", "rx1day"))


def test_invalid_algorithm_rejected():
    df, labels = make_frame()
    with pytest.raises(ValueError):
        detect(df, scaled(df), FEATS, labels, primary="xgboost")


def test_robust_deviation():
    peers = np.array([[1.0], [2.0], [3.0], [4.0], [5.0]])
    assert _robust_dev(np.array([3.0]), peers)[0] == pytest.approx(0.0)
    assert _robust_dev(np.array([6.0]), peers)[0] == pytest.approx(3 / 1.4826, rel=1e-3)


def test_anomaly_validation_is_post_hoc_association():
    flagged = np.array([True] * 4 + [False] * 8)
    counts = np.array([4, 3, 2, 5, 1, 0, 1, 0, 1, 2, 0, 1])
    bands = np.array([0, 1, 2, 2, 0, 0, 1, 1, 2, 2, 0, 1])
    v = anomaly_validation(flagged, counts, bands, 10)
    assert v["events_per_catchment_year_flagged"] == pytest.approx(0.35)
    assert v["rate_ratio"] == pytest.approx(0.35 / 0.075, rel=1e-2)
    assert len(v["elevation_stratified"]) == 3 and v["mann_whitney_p"] is not None


def test_near_constant_peers_do_not_inflate_deviation():
    """Peers with ~zero spread (e.g. no bare ground) must not turn a tiny difference into a huge deviation."""
    peers = np.zeros((20, 1))
    peers[0, 0] = 0.001
    raw = _robust_dev(np.array([0.04]), peers)[0]
    floored = _robust_dev(np.array([0.04]), peers, floor=np.array([0.25 * 0.2]))
    assert abs(raw) > 10
    assert floored[0] == pytest.approx(0.04 / 0.05)
