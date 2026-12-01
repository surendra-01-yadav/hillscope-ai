"""Unsupervised anomaly detection on the catchment feature matrix.

Two complementary modes, both on the SAME preprocessed matrix used for clustering:

A. Global anomalies — unusual multivariate feature combinations across the whole region:
   * Isolation Forest (primary) — path-length based isolation score.
   * Local Outlier Factor — density relative to the k nearest neighbours.

B. Peer-relative anomalies — a catchment compared only with comparable catchments:
   * peers = members of the same behavioural cluster (the clustering run's groups), or
     the k most similar catchments in TERRAIN space when a cluster is too small/noise
     ("terrain_knn" basis). For terrain peers the deviation is measured on the
     non-terrain features (rainfall, surface, response proxies), so "same terrain,
     different behaviour" is what gets flagged.
   * deviation per feature = (x − peer median) / (1.4826·peer MAD) in scaled feature space.
   * peer score = root-mean-square of the 3 largest |deviations| (robust to many small ones).

Explanations are transparent and traceable to feature values:
   * Isolation Forest: ablation — the change in the catchment's isolation score when one
     feature is set to the regional median (positive = that feature makes it more isolated).
   * Peer-relative: the per-feature robust deviations from the peer group.

Status rules are fixed a priori (documented in METHODOLOGY.md) and are NEVER tuned on
historical flood records. Scores are unusualness measures, not flood probabilities.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import LocalOutlierFactor, NearestNeighbors

from ..features.engineering import FEATURE_MAP

SEED = 42
ANOMALY_ALGORITHMS = {
    "isolation_forest": {"id": "isolation_forest", "name": "Isolation Forest", "role": "primary",
                         "purpose": "Global: isolates catchments whose feature combination is rare in the region."},
    "lof": {"id": "lof", "name": "Local Outlier Factor", "role": "secondary",
            "purpose": "Global-local: catchments much less dense than their nearest feature-space neighbours."},
}
PEER_BASES = {
    "cluster": "Behavioural cluster members (terrain-kNN fallback for small groups or noise)",
    "terrain_knn": "The 25 catchments most similar in terrain (elevation, relief, slope, area, shape)",
}
TERRAIN_CONTEXT = ["elev_mean", "elev_range", "slope_mean", "slope_std", "melton", "area_km2", "hypsometric"]

# Fixed, pre-registered thresholds (not tuned on validation data).
RULES = {
    "isolation_forest_flag": "decision_function < 0 (sklearn contamination='auto', Liu et al. 2008 offset)",
    "lof_flag": "LOF > 1.5 (local density at least 1.5× lower than neighbours)",
    "peer_flag": "peer score ≥ max(3.0, regional 85th percentile of peer scores) — calibrated on the internal score "
                 "distribution only, because the 3 largest of ~30 robust deviations are naturally large",
    "severity": "flagged by the primary method; percentile of primary score ≥ 0.99 extreme, ≥ 0.95 high, otherwise unusual",
    "insufficient_evidence": "> 20 % of the catchment's features imputed, or fewer than 8 peers available",
    "feature_level": "|robust deviation| < 1.5 normal; otherwise high/low relative to the comparison group",
    "deviation_scale": "peer MAD×1.4826, floored at 25 % of the regional standard deviation of that feature",
    "explanation_basis": "peer deviations if peer-unusual; else Isolation Forest ablation (IF primary) or regional "
                         "robust deviations (LOF primary)",
}
MIN_PEERS = 8
KNN_PEERS = 25
LOF_K = 20


def _pct_rank(v: np.ndarray) -> np.ndarray:
    """Percentile rank in [0, 1] (1 = most anomalous)."""
    order = v.argsort().argsort()
    return order / max(len(v) - 1, 1)


def _robust_dev(x: np.ndarray, peers: np.ndarray, floor: np.ndarray | None = None) -> np.ndarray:
    """Robust z of ``x`` against ``peers``. ``floor`` (per feature) stops near-constant peer groups
    (e.g. almost no bare ground) from turning tiny absolute differences into huge deviations."""
    med = np.median(peers, axis=0)
    mad = 1.4826 * np.median(np.abs(peers - med), axis=0)
    sd = peers.std(axis=0)
    scale = np.where(mad > 1e-6, mad, np.where(sd > 1e-6, sd, 1.0))
    if floor is not None:
        scale = np.maximum(scale, floor)
    return (x - med) / scale


def _peer_score(dev: np.ndarray) -> float:
    top = np.sort(np.abs(dev))[-3:]
    return float(np.sqrt(np.mean(top**2)))


def peer_groups(X: np.ndarray, features: list[str], labels: np.ndarray | None, basis: str):
    """Return, for each catchment, (peer indices, basis used, target feature indices)."""
    n = len(X)
    ctx = [i for i, f in enumerate(features) if f in TERRAIN_CONTEXT]
    non_ctx = [i for i in range(len(features)) if i not in ctx] or list(range(len(features)))
    nn = None
    if ctx:
        nn = NearestNeighbors(n_neighbors=min(KNN_PEERS + 1, n)).fit(X[:, ctx])
    out = []
    for i in range(n):
        if basis == "cluster" and labels is not None and labels[i] >= 0:
            members = np.where((labels == labels[i]) & (np.arange(n) != i))[0]
            if len(members) >= MIN_PEERS:
                out.append((members, "cluster", list(range(len(features)))))
                continue
        if nn is not None:
            idx = nn.kneighbors(X[i:i + 1, ctx], return_distance=False)[0]
            out.append((idx[idx != i][:KNN_PEERS], "terrain_knn", non_ctx))
        else:  # feature set without terrain context: nearest neighbours in full space
            d = np.linalg.norm(X - X[i], axis=1)
            idx = d.argsort()[1:KNN_PEERS + 1]
            out.append((idx, "feature_knn", list(range(len(features)))))
    return out


def detect(df: pd.DataFrame, X: np.ndarray, features: list[str], labels: np.ndarray | None,
           primary: str = "isolation_forest", peer_basis: str = "cluster",
           coords: list[tuple[float, float]] | None = None) -> dict:
    """Run global + peer-relative anomaly detection and build traceable explanations."""
    if primary not in ANOMALY_ALGORITHMS:
        raise ValueError(f"unknown anomaly algorithm {primary}")
    if peer_basis not in PEER_BASES:
        raise ValueError(f"unknown peer basis {peer_basis}")
    n, p = X.shape
    raw = df[features].astype(float)
    imputed = raw.isna().values
    med_raw = raw.median()

    # --- A. global
    iso = IsolationForest(n_estimators=400, contamination="auto", random_state=SEED).fit(X)
    if_dec = iso.decision_function(X)           # < 0 => anomaly
    if_score = -iso.score_samples(X)            # higher = more anomalous
    k = min(LOF_K, n - 1)
    lof = LocalOutlierFactor(n_neighbors=k).fit(X)
    lof_score = -lof.negative_outlier_factor_  # ≈1 normal, >1 sparser than neighbours

    # --- B. peer-relative
    groups = peer_groups(X, features, labels, peer_basis)
    peer_dev = np.zeros((n, p))
    peer_score = np.zeros(n)
    floor = 0.25 * X.std(axis=0)  # peer spread may not be smaller than 25 % of the regional spread
    for i, (idx, _b, targets) in enumerate(groups):
        if len(idx) == 0:
            continue
        dev = _robust_dev(X[i], X[idx], floor)
        mask = np.zeros(p, bool)
        mask[targets] = True
        dev = np.where(mask, dev, 0.0)
        peer_dev[i] = dev
        peer_score[i] = _peer_score(dev[mask])

    peer_thr = max(3.0, float(np.quantile(peer_score, 0.85)))
    flags = {
        "isolation_forest": if_dec < 0,
        "lof": lof_score > 1.5,
        "peer": peer_score >= peer_thr,
    }
    global_dev = _robust_dev(X, X)
    scores = {"isolation_forest": if_score, "lof": lof_score, "peer": peer_score}
    pct = {k_: _pct_rank(v) for k_, v in scores.items()}
    prim_flag = flags[primary]
    prim_pct = pct[primary]

    # --- Isolation Forest ablation explanations (flagged or top-decile catchments only)
    explain_idx = np.where(prim_flag | flags["peer"] | (prim_pct >= 0.9))[0]
    ablation = np.zeros((n, p))
    center = np.median(X, axis=0)
    for i in explain_idx:
        base = -iso.score_samples(X[i:i + 1])[0]
        Xa = np.repeat(X[i:i + 1], p, axis=0)
        Xa[np.arange(p), np.arange(p)] = center
        ablation[i] = base - (-iso.score_samples(Xa))

    records = []
    for i in range(n):
        peers_idx, basis_used, _t = groups[i]
        imp_frac = float(imputed[i].mean())
        insufficient = imp_frac > 0.2 or len(peers_idx) < MIN_PEERS
        if insufficient:
            status, severity = "insufficient_evidence", "insufficient"
        elif prim_flag[i]:
            status = "unusual"
            severity = "extreme" if prim_pct[i] >= 0.99 else "high" if prim_pct[i] >= 0.95 else "unusual"
        else:
            status, severity = "normal", "normal"
        # contributing features: rank by the evidence that actually flagged this catchment
        if flags["peer"][i] or not prim_flag[i]:
            basis, key = "peer_deviation", -np.abs(peer_dev[i])
        elif primary == "isolation_forest":
            basis, key = "isolation_forest_ablation", -ablation[i]
        else:
            basis, key = "regional_deviation", -np.abs(global_dev[i])
        order = np.argsort(key)
        contrib = []
        for j in order[:6]:
            f = features[j]
            meta = FEATURE_MAP.get(f)
            pv = raw.iloc[peers_idx, j] if len(peers_idx) else raw.iloc[:, j]
            z = float(peer_dev[i, j])
            zl = z if basis == "peer_deviation" else float(global_dev[i, j])
            contrib.append({
                "feature": f, "label": meta.label if meta else f, "unit": meta.unit if meta else "",
                "nature": meta.nature if meta else "", "group": meta.group if meta else "",
                "value": None if np.isnan(raw.iat[i, j]) else round(float(raw.iat[i, j]), 4),
                "imputed": bool(imputed[i, j]),
                "peer_median": round(float(pv.median()), 4),
                "peer_p10": round(float(pv.quantile(0.1)), 4), "peer_p90": round(float(pv.quantile(0.9)), 4),
                "region_median": round(float(med_raw.iloc[j]), 4),
                "deviation": round(z, 3),
                "regional_deviation": round(float(global_dev[i, j]), 3),
                "level": "normal" if abs(zl) < 1.5 else ("high" if zl > 0 else "low"),
                "if_contribution": round(float(ablation[i, j]), 4) if i in set(explain_idx) else None,
            })
        records.append({
            "catchment_id": str(df["catchment_id"].iloc[i]),
            "lon": coords[i][0] if coords else None, "lat": coords[i][1] if coords else None,
            "status": status, "severity": severity,
            "primary_score": round(float(scores[primary][i]), 5),
            "primary_percentile": round(float(prim_pct[i]), 4),
            "scores": {k_: round(float(v[i]), 5) for k_, v in scores.items()},
            "percentiles": {k_: round(float(v[i]), 4) for k_, v in pct.items()},
            "flags": {k_: bool(v[i]) for k_, v in flags.items()},
            "n_methods_flagging": int(sum(bool(v[i]) for v in flags.values())),
            "peer_basis": basis_used, "peer_count": int(len(peers_idx)),
            "peer_cluster": None if labels is None else int(labels[i]),
            "peer_relative": "unusual relative to peers" if flags["peer"][i] else "consistent with peers",
            "imputed_fraction": round(imp_frac, 3),
            "explanation_basis": basis,
            "contributors": contrib,
        })

    # --- summaries
    def _jacc(a, b):
        u = (a | b).sum()
        return round(float((a & b).sum() / u), 3) if u else None

    from scipy.stats import spearmanr
    keys = list(scores)
    agreement = {f"{a}~{b}": {"jaccard_flags": _jacc(flags[a], flags[b]),
                               "spearman_scores": round(float(spearmanr(scores[a], scores[b]).statistic), 3)}
                 for ai, a in enumerate(keys) for b in keys[ai + 1:]}
    counts = pd.Series([r["severity"] for r in records]).value_counts().to_dict()
    hist, edges = np.histogram(scores[primary], bins=24)
    thr = float(-iso.offset_) if primary == "isolation_forest" else 1.5
    feature_freq = pd.Series([c["feature"] for r in records if r["status"] == "unusual"
                              for c in r["contributors"][:3]]).value_counts().head(8)
    by_cluster = {}
    if labels is not None:
        for c in sorted(set(labels.tolist())):
            m = labels == c
            by_cluster[str(int(c))] = {"n": int(m.sum()), "unusual": int((prim_flag & m).sum()),
                                       "peer_unusual": int((flags["peer"] & m).sum())}
    return {
        "primary": primary, "primary_name": ANOMALY_ALGORITHMS[primary]["name"],
        "peer_basis": peer_basis, "peer_basis_description": PEER_BASES[peer_basis],
        "algorithms": list(ANOMALY_ALGORITHMS.values()),
        "params": {"isolation_forest": {"n_estimators": 400, "contamination": "auto", "random_state": SEED},
                   "lof": {"n_neighbors": k}, "peer": {"min_peers": MIN_PEERS, "knn_peers": KNN_PEERS,
                                                       "terrain_context": [f for f in features if f in TERRAIN_CONTEXT]}},
        "rules": RULES,
        "thresholds": {"isolation_forest": 0.0, "lof": 1.5, "peer": round(peer_thr, 3)},
        "counts": {"normal": int(counts.get("normal", 0)), "unusual": int(counts.get("unusual", 0)),
                   "high": int(counts.get("high", 0)), "extreme": int(counts.get("extreme", 0)),
                   "insufficient": int(counts.get("insufficient", 0))},
        "n_flagged": {k_: int(v.sum()) for k_, v in flags.items()},
        "agreement": agreement,
        "histogram": {"counts": hist.tolist(), "edges": [round(float(e), 5) for e in edges], "threshold": round(thr, 5)},
        "top_contributing_features": [{"feature": f, "label": FEATURE_MAP[f].label if f in FEATURE_MAP else f, "count": int(c)}
                                      for f, c in feature_freq.items()],
        "by_cluster": by_cluster,
        "records": records,
        "note": "Anomaly scores measure how unusual a catchment's environmental feature combination is. "
                "They are not flood probabilities and do not confirm flash floods.",
    }


def anomaly_validation(flagged: np.ndarray, counts: np.ndarray, bands: np.ndarray, n_years: int) -> dict:
    """Post-hoc: do flagged catchments have more recorded events? Also stratified by elevation band."""
    from scipy.stats import mannwhitneyu
    a, b = counts[flagged], counts[~flagged]
    res = {
        "n_flagged": int(flagged.sum()), "n_normal": int((~flagged).sum()),
        "events_per_catchment_year_flagged": round(float(a.mean() / n_years), 4) if len(a) else None,
        "events_per_catchment_year_normal": round(float(b.mean() / n_years), 4) if len(b) else None,
        "association_rate_flagged": round(float((a > 0).mean()), 3) if len(a) else None,
        "association_rate_normal": round(float((b > 0).mean()), 3) if len(b) else None,
    }
    res["rate_ratio"] = (round(res["events_per_catchment_year_flagged"] / res["events_per_catchment_year_normal"], 3)
                         if res.get("events_per_catchment_year_normal") else None)
    if len(a) >= 3 and len(b) >= 3 and len(np.unique(counts)) > 1:
        u = mannwhitneyu(a, b, alternative="two-sided")
        res["mann_whitney_p"] = float(u.pvalue)
        res["rank_biserial"] = round(float(1 - 2 * u.statistic / (len(a) * len(b))), 3)
    else:
        res["mann_whitney_p"] = None
        res["rank_biserial"] = None
    strata = []
    for band in sorted(set(bands.tolist())):
        m = bands == band
        fa, fb = counts[m & flagged], counts[m & ~flagged]
        strata.append({"band": int(band), "n_flagged": int(len(fa)), "n_normal": int(len(fb)),
                       "rate_flagged": round(float(fa.mean() / n_years), 4) if len(fa) else None,
                       "rate_normal": round(float(fb.mean() / n_years), 4) if len(fb) else None})
    ratios = [s["rate_flagged"] / s["rate_normal"] for s in strata
              if s["rate_flagged"] is not None and s["rate_normal"] and s["n_flagged"] >= 2]
    res["elevation_stratified"] = strata
    res["mean_within_band_rate_ratio"] = round(float(np.mean(ratios)), 3) if ratios else None
    return res
