"""Generate the paper's one-column figures from the stored HillScope runs (no synthetic data).

Run from the repository root:  python paper/make_figures.py
"""
import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import geopandas as gpd  # noqa: E402
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

OUT = ROOT / "paper" / "figures"
OUT.mkdir(parents=True, exist_ok=True)
RUNS = ROOT / "data" / "processed" / "runs"
W = 3.45  # IEEE column width (inches)
plt.rcParams.update({"font.family": "DejaVu Serif", "font.size": 7.2, "axes.titlesize": 7.6, "axes.labelsize": 7.2,
                     "xtick.labelsize": 6.6, "ytick.labelsize": 6.6, "legend.fontsize": 6.4, "axes.linewidth": 0.6})
GREY, BLUE, ORANGE, RED = "#8a96a3", "#2f6db3", "#e8892c", "#b3121f"


def run(rid):
    return json.loads((RUNS / f"{rid}.json").read_text(encoding="utf-8"))


def best_runs():
    best = {}
    for f in glob.glob(str(RUNS / "*.json")):
        r = json.loads(Path(f).read_text(encoding="utf-8"))
        k = (r["region"]["id"], r["period"]["id"], r["feature_set"]["id"], r.get("requested_algorithm") or r["algorithm"])
        if k not in best or r["created_at"] > best[k]["created_at"]:
            best[k] = r
    return best


def save(fig, name):
    fig.savefig(OUT / f"{name}.png", dpi=300, bbox_inches="tight")
    fig.savefig(OUT / f"{name}.pdf", bbox_inches="tight")
    plt.close(fig)


# 1 ------------------------------------------------------------- architecture (vertical, one column)
def fig_architecture():
    fig, ax = plt.subplots(figsize=(W, 5.0))
    ax.set_xlim(0, 10); ax.set_ylim(0, 14.6); ax.axis("off")
    boxes = [
        (13.2, "Data sources", "HydroBASINS L12 · Copernicus GLO-90 · CHIRPS v2.0\nERA5/ERA5-Land · WorldCover · SoilGrids · HydroRIVERS", "#eef2f6"),
        (11.35, "Ingestion & cache", "cached downloads; provenance manifest (URL, time,\nSHA-256); COG window reads; CRS checks", "#eef2f6"),
        (9.5, "Feature engineering", "36 candidate features per catchment: terrain, rainfall\nregime, surface, estimated response proxies", "#e6eef8"),
        (7.65, "Preprocessing", "imputation · log1p (skew > 1) · |ρ| > 0.9 pruning ·\nrobust scaling (median/IQR), winsorised at ±5", "#e6eef8"),
        (5.8, "Behaviour discovery", "K-Means · Ward · DBSCAN · HDBSCAN · GMM\nsweeps, internal metrics, bootstrap stability", "#fdf1e4"),
        (3.95, "Anomaly detection", "Isolation Forest · LOF · peer-relative deviations\nwithin behaviour groups; feature-level explanations", "#fdf1e4"),
        (2.1, "Post-hoc validation", "IFI / DFO flood records · elevation-band baseline\n(never used for fitting or selection)", "#f3ecf7"),
        (0.25, "Delivery", "FastAPI jobs + SQLite · React/MapLibre map · PDF reports", "#e9f5ec"),
    ]
    for y, title, body, col in boxes:
        ax.add_patch(FancyBboxPatch((0.25, y), 9.5, 1.3, boxstyle="round,pad=0.02,rounding_size=0.18", fc=col, ec="#4a5866", lw=0.7))
        ax.text(0.55, y + 1.02, title, fontsize=7.2, fontweight="bold", va="center", color="#1c2733")
        ax.text(0.55, y + 0.4, body, fontsize=5.5, va="center", color="#33414e", linespacing=1.25)
    for (y, *_), (y2, *_) in zip(boxes[:-1], boxes[1:]):
        ax.add_patch(FancyArrowPatch((5, y), (5, y2 + 1.3), arrowstyle="-|>", mutation_scale=7, lw=0.8, color="#4a5866"))
    save(fig, "fig1_architecture")


# 2 ------------------------------------------------------------- study area
def fig_study_area(aoi_run):
    from app.config import REGIONS
    from app.data.vector import region_polygon
    fig, ax = plt.subplots(figsize=(W, 2.55))
    for rid, col in (("uttarakhand", "#2f6db3"), ("himachal", "#1f8a5b")):
        g = gpd.read_file(ROOT / "data" / "processed" / rid / "base_features.gpkg")
        region_polygon(REGIONS[rid]).boundary.plot(ax=ax, color="#333", lw=0.6)
        g.plot(ax=ax, facecolor=col, edgecolor="white", lw=0.12, alpha=0.55)
    r = run(aoi_run)
    gpd.GeoSeries([__import__("shapely.geometry", fromlist=["shape"]).shape(r["aoi"]["geometry"])], crs="EPSG:4326").boundary.plot(ax=ax, color="#7cc800", lw=1.1)
    bb = dict(fc="white", ec="none", alpha=0.85, pad=1)
    ax.text(77.75, 33.05, "Himachal Pradesh (386)", fontsize=5.8, color="#1f6b46", bbox=bb)
    ax.text(79.75, 31.45, "Uttarakhand\n(322)", fontsize=5.8, color="#244f86", bbox=bb)
    ax.text(76.9, 29.75, "Tehri sub-basin\n(AOI case study)", fontsize=5.4, color="#4f8a00", bbox=bb)
    ax.set_xlim(75.4, 81.4)
    ax.set_xlabel("Longitude (°E)"); ax.set_ylabel("Latitude (°N)")
    ax.set_aspect(1 / np.cos(np.radians(30.8)))
    ax.grid(lw=0.3, color="#ddd")
    save(fig, "fig2_study_area")


# 3 ------------------------------------------------------------- algorithm comparison
def fig_models(best):
    r = best[("uttarakhand", "2001-2020", "behavioural", "auto")]
    names = {"kmeans": "K-Means", "hierarchical": "Ward", "dbscan": "DBSCAN", "hdbscan": "HDBSCAN", "gmm": "GMM"}
    comp = r["comparison"]
    lab = [f"{names[c['algorithm']]}\n(k={c['metrics']['n_clusters']})" for c in comp] + ["Elev.\nbands"]
    sil = [c["metrics"]["silhouette"] for c in comp] + [r["baseline"]["metrics"]["silhouette"]]
    stab = [c["metrics"]["stability"] for c in comp] + [np.nan]
    noise = [c["metrics"]["noise_fraction"] for c in comp] + [0]
    x = np.arange(len(lab))
    fig, ax = plt.subplots(figsize=(W, 1.95))
    ax.bar(x - 0.19, sil, 0.36, color=BLUE, label="Silhouette")
    ax.bar(x + 0.19, stab, 0.36, color=GREY, label="Bootstrap stability (ARI)")
    for xi, n in zip(x, noise):
        if n > 0:
            ax.text(xi, 1.0, f"{n * 100:.0f}% noise", ha="center", fontsize=5.6, color=RED)
    ax.set_xticks(x, lab)
    ax.tick_params(axis="x", labelsize=5.6)
    ax.set_ylim(0, 1.08)
    ax.legend(loc="upper center", ncol=2, frameon=False, bbox_to_anchor=(0.5, 1.2))
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    save(fig, "fig3_models")


# 4 ------------------------------------------------------------- validation (ε²) clusters vs baseline
def fig_validation(best):
    fsn = {"behavioural": "Full", "rain_terrain": "Rain+\nterrain", "rain_response": "Rain\nresponse"}
    fig, axs = plt.subplots(1, 2, figsize=(W, 2.0), sharey=True)
    for ax, reg, title in ((axs[0], "uttarakhand", "Uttarakhand"), (axs[1], "himachal", "Himachal Pradesh")):
        rows = []
        for fs in fsn:
            r = best[(reg, "2001-2020", fs, "auto")]
            w = r["validation"]["windows"]["out_of_period"]["all"]
            rows.append((fsn[fs], w["clusters"]["epsilon_squared"] or 0, w["baseline_same_k"]["epsilon_squared"] or 0))
        x = np.arange(len(rows))
        ax.bar(x - 0.19, [a for _, a, _ in rows], 0.36, color=ORANGE, label="Discovered groups")
        ax.bar(x + 0.19, [b for _, _, b in rows], 0.36, color=GREY, label="Elevation bands (same k)")
        ax.set_xticks(x, [n for n, _, _ in rows], rotation=0)
        ax.set_title(title)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    axs[0].set_ylabel("ε² (Kruskal–Wallis)")
    axs[0].legend(loc="upper center", ncol=2, frameon=False, bbox_to_anchor=(1.05, 1.32))
    save(fig, "fig4_validation")


# 5 ------------------------------------------------------------- anomaly score distribution
def fig_scores(rid):
    a = run(rid)["anomaly"]
    s = np.array([r["scores"]["isolation_forest"] for r in a["records"]])
    sev = np.array([r["severity"] for r in a["records"]])
    thr = a["histogram"]["threshold"]
    bins = np.linspace(s.min(), s.max(), 28)
    fig, ax = plt.subplots(figsize=(W, 1.7))
    ax.hist([s[sev == "normal"], s[sev == "unusual"], s[sev == "high"], s[sev == "extreme"]], bins=bins, stacked=True,
            color=["#9fb4c8", "#f5a623", "#e8412c", "#9e0b16"], label=["Normal", "Unusual", "High", "Extreme"], edgecolor="white", lw=0.3)
    ax.axvline(thr, color="#222", ls="--", lw=0.8)
    ax.text(thr, ax.get_ylim()[1] * 0.92, " decision threshold", fontsize=5.8, va="top")
    ax.set_xlabel("Isolation Forest anomaly score  (−score_samples)")
    ax.set_ylabel("Catchments")
    ax.legend(frameon=False, ncol=4, loc="upper center", bbox_to_anchor=(0.5, 1.22))
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    save(fig, "fig5_scores")


# 6 ------------------------------------------------------------- CHIRPS step change
def fig_chirps():
    from app.config import PERIODS, REGIONS
    from app.layers import _chirps_grids, _mask
    from rasterio.transform import Affine
    from app.reports.assessment import pettitt
    reg = REGIONS["uttarakhand"]
    g = _chirps_grids(reg, PERIODS["2001-2020"])
    m = _mask(reg, g["mean"].shape, Affine(*g["transform"]))
    yearly = np.array([np.nanmean(a[m]) for a in g["annual"]])
    years = [int(y) for y in g["years"]]
    p = pettitt(yearly, years)
    fig, ax = plt.subplots(figsize=(W, 1.6))
    ax.bar(years, yearly, color=["#bf812d" if y < p["change_year"] else "#2b8cbe" for y in years], width=0.75)
    ax.hlines([p["mean_before"]], years[0] - 0.4, p["change_year"] - 0.6, color="#5a3a10", lw=0.9, ls="--")
    ax.hlines([p["mean_after"]], p["change_year"] - 0.4, years[-1] + 0.4, color="#0d3b5e", lw=0.9, ls="--")
    ax.set_ylabel("Annual rainfall (mm)")
    ax.set_xticks(years[::3], [str(y) for y in years[::3]])
    ax.set_ylim(0, max(yearly) * 1.18)
    ax.text(years[0], max(yearly) * 1.08, f"Pettitt change point {p['change_year']}, p = {p['p']:.1e}", fontsize=5.8)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    save(fig, "fig6_chirps")
    return {"years": years, "yearly": [round(float(v), 1) for v in yearly], **{k: (round(v, 6) if isinstance(v, float) else v) for k, v in p.items()}}


# 7 ------------------------------------------------------------- AOI satellite map (one column)
def fig_aoi_map(rid):
    from app.reports.assessment import _context, assessment_map
    r = run(rid)
    aoi = dict(r["aoi"])
    ctx = _context(r, aoi)
    fig, _ = assessment_map(r, aoi, ctx, {"anomalies": True, "rivers": True}, width_in=W, show_legend=False)
    for t in fig.axes[1:]:  # drop the inset title clutter at column width
        t.set_title("")
    for ax in fig.axes:  # attribution is clipped at column width; it is given in the caption instead
        for t in ax.texts:
            if "Esri" in t.get_text():
                t.set_visible(False)
    fig.savefig(OUT / "fig7_aoi_map.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


# 8 ------------------------------------------------------------- peer comparison for the top anomaly
def fig_peer(rid):
    from app.main import anomaly_investigation
    r = run(rid)
    ids = set(r["aoi"]["catchment_ids"])
    top = sorted([x for x in r["anomaly"]["records"] if x["catchment_id"] in ids and x["status"] == "unusual"], key=lambda x: -x["primary_score"])[0]
    inv = anomaly_investigation(rid, top["catchment_id"])
    keys = [c["feature"] for c in inv["anomaly"]["contributors"]][:4]
    comp = [c for c in inv["comparison"] if c["key"] in keys]
    comp.sort(key=lambda c: keys.index(c["key"]))
    fig, axs = plt.subplots(len(comp), 1, figsize=(W, 0.5 * len(comp) + 0.25))
    for ax, c in zip(axs, comp):
        p = c["peer"]
        lo, hi = min(p["p10"], c["value"]), max(p["p90"], c["value"])
        pad = (hi - lo) * 0.08
        ax.hlines(0, p["p10"], p["p90"], color="#c7d0d8", lw=4)
        ax.hlines(0, p["p25"], p["p75"], color="#7f8f9c", lw=6)
        ax.vlines(p["median"], -0.35, 0.35, color="#111", lw=1.1)
        ax.plot([c["value"]], [0], "o", ms=5.5, color=RED, mec="white", mew=0.9)
        ax.set_xlim(lo - pad, hi + pad); ax.set_ylim(-0.6, 0.6); ax.set_yticks([])
        ax.set_title(f"{c['label']} ({c['unit']})", loc="left", fontsize=6.4, pad=1.5)
        for sp in ("left", "right", "top"):
            ax.spines[sp].set_visible(False)
    fig.tight_layout(h_pad=0.4)
    save(fig, "fig8_peer")
    return {"catchment": top["catchment_id"], "peers": inv["peer_count"], "score": top["primary_score"], "severity": top["severity"],
            "contributors": [{k: c[k] for k in ("label", "unit", "value", "peer_median", "deviation", "level", "nature")} for c in inv["anomaly"]["contributors"][:4]]}


if __name__ == "__main__":
    best = best_runs()
    facts = {}
    fig_architecture()
    fig_study_area("3e2027cad5dc")
    fig_models(best)
    fig_validation(best)
    fig_scores("b9bdd9fc918f")
    facts["chirps"] = fig_chirps()
    fig_aoi_map("3e2027cad5dc")
    facts["peer"] = fig_peer("3e2027cad5dc")
    (ROOT / "paper" / "figure_facts.json").write_text(json.dumps(facts, indent=1), encoding="utf-8")
    print("figures written to", OUT)
