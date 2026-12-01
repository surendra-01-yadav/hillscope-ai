"""HillScope AI — Catchment Behaviour Assessment report (A4 portrait, one column, map-led).

Every number, sentence fragment and map element is derived from the stored run, the selected AOI and
the cached source datasets. Explanations are generated from actual feature comparisons.
"""
from __future__ import annotations

import io
import uuid
from datetime import datetime, timezone

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402
from PIL import Image as PILImage  # noqa: E402
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.platypus import (  # noqa: E402
    Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)
from shapely.geometry import shape  # noqa: E402

from .. import basemap, catalog, layers, thematic  # noqa: E402
from ..config import PROCESSED_DIR, REGIONS, REPORTS_DIR  # noqa: E402
from ..features.engineering import FEATURE_MAP  # noqa: E402

NAVY = colors.HexColor("#14202b")
INK = colors.HexColor("#1b232b")
MUTED = colors.HexColor("#5f6b76")
RULE = colors.HexColor("#d5dbe0")
LIME = "#9be22d"
SEV = {"extreme": "#9e0b16", "high": "#e8412c", "unusual": "#f5a623"}
SEV_LABEL = {"extreme": "Extreme anomaly", "high": "High anomaly", "unusual": "Unusual"}
PAGE_W = 182  # usable width (mm)

H1 = ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=13, leading=16, textColor=INK, spaceBefore=4, spaceAfter=4)
H2 = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=10.5, leading=13, textColor=INK, spaceBefore=8, spaceAfter=3)
B = ParagraphStyle("b", fontName="Helvetica", fontSize=9, leading=12.6, textColor=INK)
BB = ParagraphStyle("bb", parent=B, fontName="Helvetica-Bold")
S = ParagraphStyle("s", fontName="Helvetica", fontSize=7.6, leading=10, textColor=MUTED)
CELL = ParagraphStyle("cell", fontName="Helvetica", fontSize=8, leading=10, textColor=INK)
HDR = ParagraphStyle("hdr", fontName="Helvetica-Bold", fontSize=7.6, leading=9.5, textColor=colors.white)
CALLOUT = ParagraphStyle("call", parent=B, backColor=colors.HexColor("#f2f5f7"), borderPadding=(6, 7, 6, 7), leftIndent=0)


def _fmt(v, d=1, unit=""):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "–"
    s = f"{v:,.{d}f}"
    return f"{s} {unit}".strip()


def _img(fig, width_mm: float, dpi: int = 220) -> Image:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    buf.seek(0)
    im = Image(buf)
    im.drawHeight = width_mm * mm * im.imageHeight / im.imageWidth
    im.drawWidth = width_mm * mm
    return im


def _table(rows, widths, zebra=True, font=8):
    rows = [[Paragraph(str(c), HDR if i == 0 else CELL) if isinstance(c, (str, int, float)) else c for c in r] for i, r in enumerate(rows)]
    t = Table(rows, colWidths=[w * mm for w in widths], repeatRows=1)
    st = [("BACKGROUND", (0, 0), (-1, 0), NAVY), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
          ("LINEBELOW", (0, 1), (-1, -1), 0.3, RULE), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
          ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
    if zebra:
        st.append(("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f6f8f9")]))
    t.setStyle(TableStyle(st))
    return t


def _kpis(items: list[tuple[str, str]]) -> Table:
    cells = [[Paragraph(f"<font size=15><b>{v}</b></font><br/><font size=7 color='#5f6b76'>{k.upper()}</font>", ParagraphStyle("k", fontName="Helvetica", fontSize=8, leading=17, textColor=INK, alignment=1)) for k, v in items]]
    t = Table(cells, colWidths=[PAGE_W / len(items) * mm] * len(items))
    t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.5, RULE), ("INNERGRID", (0, 0), (-1, -1), 0.5, RULE),
                           ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6), ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fafbfc"))]))
    return t


# ----------------------------------------------------------------------------- data assembly
def _context(res: dict, aoi: dict) -> dict:
    region = REGIONS[res["region"]["id"]]
    g = gpd.read_file(PROCESSED_DIR / region["id"] / f"features_{res['period']['id']}.gpkg")
    ids = set(aoi["catchment_ids"])
    ga = g[g["catchment_id"].isin(ids)].reset_index(drop=True)
    recs = {r["catchment_id"]: r for r in res["anomaly"]["records"] if r["catchment_id"] in ids}
    flagged = sorted([r for r in recs.values() if r["status"] == "unusual"], key=lambda r: -r["primary_score"])
    asg = {a["catchment_id"]: a for a in res["assignments"]}
    names = {p["cluster"]: p["name"] for p in res["profiles"]}
    ga_ea = ga.to_crs("EPSG:6933")
    ga["area_true"] = ga_ea.area / 1e6
    cen = ga_ea.centroid.to_crs("EPSG:4326")
    ga["clon"], ga["clat"] = cen.x, cen.y
    return {"region": region, "g": g, "ga": ga, "recs": recs, "flagged": flagged, "asg": asg, "names": names,
            "anom_ids": [r["catchment_id"] for r in flagged]}


# ----------------------------------------------------------------------------- map
def _overlay(ax, png: bytes, coords, alpha: float, z: int):
    img = np.array(PILImage.open(io.BytesIO(png)).convert("RGBA"))
    (lon0, lat0), _, (lon1, lat1), _ = coords
    mx0, my1 = basemap.lonlat_to_merc(lon0, lat0)
    mx1, my0 = basemap.lonlat_to_merc(lon1, lat1)
    img = img.astype(float) / 255
    img[..., 3] *= alpha
    ax.imshow(img, extent=[mx0, mx1, my0, my1], interpolation="nearest", zorder=z)


def _geoms_merc(geoms):
    return gpd.GeoSeries(list(geoms), crs="EPSG:4326").to_crs("EPSG:3857")


def assessment_map(res, aoi, ctx, lay: dict, width_in=7.2, show_legend=True):
    """Satellite map of the AOI with the requested thematic layers, legend, scale bar, north arrow and inset."""
    geom = shape(aoi["geometry"])
    x0, y0, x1, y1 = geom.bounds
    pad = max(x1 - x0, y1 - y0) * 0.08
    bbox = (x0 - pad, y0 - pad, x1 + pad, y1 + pad)
    img, ext, zoom = basemap.mosaic(bbox, target_px=2000)
    mx0, my0 = basemap.lonlat_to_merc(bbox[0], bbox[1])
    mx1, my1 = basemap.lonlat_to_merc(bbox[2], bbox[3])
    aspect = (my1 - my0) / (mx1 - mx0)
    fig, ax = plt.subplots(figsize=(width_in, width_in * aspect))
    fig.patch.set_facecolor("white")
    ax.imshow(img, extent=ext, zorder=0)
    ax.set_xlim(mx0, mx1)
    ax.set_ylim(my0, my1)
    ax.set_axis_off()
    handles = []
    rid = res["region"]["id"]
    period = res["period"]["id"]
    if lay.get("terrain"):
        if lay["terrain"] in ("elevation_class", "slope_class"):
            png, meta = thematic.classified_terrain(ctx["region"], lay["terrain"].split("_")[0], aoi)
            handles += [Patch(facecolor=c["color"], edgecolor="none", label=c["label"]) for c in meta["classes"]]
        else:
            png, meta = layers.render(rid, lay["terrain"], period, None, None, aoi)
        _overlay(ax, png, meta["coordinates"], lay.get("terrain_opacity", 0.6), 1)
    if lay.get("rain"):
        png, meta = layers.render(rid, lay["rain"], period, lay.get("year"), None, aoi)
        _overlay(ax, png, meta["coordinates"], lay.get("rain_opacity", 0.65), 2)
        handles.append(Patch(facecolor=meta["stops"][-2] if meta.get("stops") else "#2b8cbe", label=f"{meta['label']}{' ' + str(meta['year']) if meta.get('year') else ''} ({_fmt(meta['vmin'], 0)}–{_fmt(meta['vmax'], 0)} {meta['unit']})"))
    if lay.get("builtup"):
        png, meta = thematic.builtup_layer(aoi, ctx["anom_ids"], res["run_id"])
        _overlay(ax, png, meta["coordinates"], 1.0, 3)
        handles += [Patch(facecolor=c["color"], label=c["label"]) for c in meta["classes"]]
    if lay.get("rivers"):
        rv = gpd.GeoDataFrame.from_features(layers.rivers_geojson(rid, aoi=aoi)["features"], crs="EPSG:4326").to_crs("EPSG:3857")
        if len(rv):
            minor, major = rv[rv["ORD_STRA"] < 4], rv[rv["ORD_STRA"] >= 4]
            minor.plot(ax=ax, color="#3fa9f5", linewidth=0.45, alpha=0.85, zorder=4)
            major.plot(ax=ax, color="#0b3d91", linewidth=1.6, zorder=4)
            handles += [Line2D([], [], color="#0b3d91", lw=1.6, label="River (Strahler ≥ 4)"), Line2D([], [], color="#3fa9f5", lw=0.6, label="Stream")]
    if lay.get("anomalies", True) and ctx["flagged"]:
        gsel = ctx["g"][ctx["g"]["catchment_id"].isin(ctx["anom_ids"])].copy()
        gsel["sev"] = gsel["catchment_id"].map({r["catchment_id"]: r["severity"] for r in ctx["flagged"]})
        gm = gsel.to_crs("EPSG:3857")
        for sev, col in SEV.items():
            part = gm[gm["sev"] == sev]
            if len(part):
                part.plot(ax=ax, facecolor=col, alpha=0.30, edgecolor="none", zorder=5)
                part.plot(ax=ax, facecolor="none", edgecolor=col, linewidth=1.6, zorder=6)
                handles.append(Patch(facecolor=col + "4d", edgecolor=col, label=f"{SEV_LABEL[sev]} catchment"))
        for r in ctx["flagged"][:9]:
            px, py = basemap.lonlat_to_merc(r["lon"], r["lat"])
            ax.annotate(str(ctx["flagged"].index(r) + 1), (px, py), color="white", fontsize=7, fontweight="bold", ha="center", va="center", zorder=8,
                        bbox=dict(boxstyle="circle,pad=0.25", fc=SEV[r["severity"]], ec="white", lw=0.8))
    if lay.get("floods"):
        from ..main import event_extents, event_locations
        ext_fc = event_extents(rid, aoi["aoi_id"])
        if ext_fc["features"]:
            ge = gpd.GeoDataFrame.from_features(ext_fc["features"], crs="EPSG:4326").to_crs("EPSG:3857")
            ge.plot(ax=ax, facecolor="none", edgecolor="#a259ff", linewidth=0.9, linestyle="--", zorder=5)
            handles.append(Line2D([], [], color="#a259ff", lw=0.9, ls="--", label="Historical large-flood extent (DFO)"))
        loc = event_locations(rid, 2001, 2023, False, aoi["aoi_id"])
        for f in loc["features"]:
            if f["properties"]["kind"] != "ifi":
                continue
            px, py = basemap.lonlat_to_merc(*f["geometry"]["coordinates"])
            ax.scatter([px], [py], marker="s", s=46, c="#19c3e6", edgecolors="white", linewidths=0.8, zorder=7)
            ax.annotate(str(f["properties"]["count"]), (px, py), xytext=(5, 5), textcoords="offset points", fontsize=6.5, color="white", zorder=8,
                        bbox=dict(boxstyle="round,pad=0.15", fc="#0b3d4f", ec="none", alpha=0.8))
        if any(f["properties"]["kind"] == "ifi" for f in loc["features"]):
            handles.append(Line2D([], [], marker="s", color="w", markerfacecolor="#19c3e6", markersize=6, lw=0, label="IFI records (district, count)"))
    aoi_m = _geoms_merc([geom])
    aoi_m.boundary.plot(ax=ax, color=LIME, linewidth=1.6, zorder=9)
    handles.insert(0, Line2D([], [], color=LIME, lw=1.6, label="Assessment area"))
    # scale bar + north arrow
    lat_c = (bbox[1] + bbox[3]) / 2
    span_km = (bbox[2] - bbox[0]) * 111.32 * np.cos(np.radians(lat_c))
    nice = [1, 2, 5, 10, 20, 25, 50, 100][int(np.argmin([abs(n - span_km / 5) for n in [1, 2, 5, 10, 20, 25, 50, 100]]))]
    bar_m = nice * 1000 / np.cos(np.radians(lat_c))
    bx, by = mx0 + (mx1 - mx0) * 0.04, my0 + (my1 - my0) * 0.04
    ax.add_patch(Rectangle((bx, by), bar_m, (my1 - my0) * 0.008, color="white", zorder=10))
    ax.text(bx + bar_m / 2, by + (my1 - my0) * 0.02, f"{nice} km", color="white", fontsize=7, ha="center", zorder=10, fontweight="bold")
    ax.annotate("N", xy=(mx1 - (mx1 - mx0) * 0.04, my1 - (my1 - my0) * 0.05), xytext=(mx1 - (mx1 - mx0) * 0.04, my1 - (my1 - my0) * 0.13),
                arrowprops=dict(arrowstyle="-|>", color="white", lw=1.3), color="white", fontsize=8, ha="center", fontweight="bold", zorder=10)
    if show_legend:
        leg = ax.legend(handles=handles, loc="lower right", fontsize=6.4, frameon=True, framealpha=0.92, borderpad=0.6, labelspacing=0.45, handlelength=1.6)
        leg.get_frame().set_edgecolor("#bbbbbb")
        leg.set_zorder(11)
    # locator inset
    ins = fig.add_axes([0.012, 0.66, 0.2, 0.32])
    rg = gpd.GeoSeries([layers._region_shape(ctx["region"])], crs="EPSG:4326")
    rg.plot(ax=ins, facecolor="#eef1f3", edgecolor="#3b4a56", linewidth=0.6)
    gpd.GeoSeries([geom], crs="EPSG:4326").plot(ax=ins, facecolor=LIME, edgecolor="#2d5a00", linewidth=0.6)
    ins.set_xticks([]); ins.set_yticks([]); ins.set_xlabel(""); ins.set_ylabel("")
    ins.set_facecolor("white")
    for sp in ins.spines.values():
        sp.set_edgecolor("#3b4a56"); sp.set_linewidth(0.6)
    ins.set_title(ctx["region"]["name"], fontsize=6, pad=2)
    ax.text(0.995, 0.003, basemap.ATTRIBUTION, transform=ax.transAxes, fontsize=5, color="white", ha="right", va="bottom", zorder=12)
    return fig, zoom


# ----------------------------------------------------------------------------- explanations
def explain(rec: dict, res: dict, ctx: dict) -> str:
    """Plain-language explanation generated from the catchment's actual contributor comparisons."""
    sev = SEV_LABEL.get(rec["severity"], rec["severity"]).lower()
    grp = ctx["names"].get(ctx["asg"][rec["catchment_id"]]["cluster"], "its behaviour group")
    peers = "its behavioural peers" if rec["peer_basis"] == "cluster" else "catchments with similar terrain"
    notable = [c for c in rec["contributors"] if c["level"] != "normal"][:2] or rec["contributors"][:1]
    parts = []
    for c in notable:
        if c["value"] is None:
            continue
        rel = "higher" if c["value"] > c["peer_median"] else "lower"
        parts.append(f"its {c['label'].lower()} ({_fmt(c['value'], 2 if abs(c['value']) < 10 else 0)} {c['unit']}) is {rel} than {peers} "
                     f"(median {_fmt(c['peer_median'], 2 if abs(c['peer_median']) < 10 else 0)} {c['unit']}; "
                     f"{'estimated proxy' if c['nature'] == 'estimated' else c['nature']})")
    methods = [m for m, f in rec["flags"].items() if f]
    mtxt = {"isolation_forest": "Isolation Forest", "lof": "Local Outlier Factor", "peer": "the peer comparison"}
    return (f"<b>Catchment {rec['catchment_id']}</b> was identified as an <b>{sev}</b> (score {rec['primary_score']:.3f}, "
            f"{round(rec['primary_percentile'] * 100)}th percentile of the region) because its environmental feature profile differs from the "
            f"reference catchments; it was flagged by {', '.join(mtxt[m] for m in methods) or 'the primary detector'}. "
            f"It belongs to the group <i>{grp}</i>. " + ("In particular, " + "; ".join(parts) + ". " if parts else "")
            + "This indicates unusual environmental characteristics, not a confirmed or predicted flash-flood event.")


def peer_chart(inv: dict, width_mm=170):
    keys = [c["feature"] for c in inv["anomaly"]["contributors"]][:5]
    comp = [c for c in inv["comparison"] if c["key"] in keys and c["peer"] and c["value"] is not None]
    comp.sort(key=lambda c: keys.index(c["key"]))
    fig, axs = plt.subplots(len(comp), 1, figsize=(7.0, 0.46 * len(comp) + 0.4))
    axs = np.atleast_1d(axs)
    for ax, c in zip(axs, comp):
        p = c["peer"]
        lo, hi = min(p["p10"], c["value"], c["region"]["p10"]), max(p["p90"], c["value"], c["region"]["p90"])
        ax.hlines(0, p["p10"], p["p90"], color="#c7d0d8", lw=5)
        ax.hlines(0, p["p25"], p["p75"], color="#7f8f9c", lw=7)
        ax.vlines(p["median"], -0.35, 0.35, color="#1b232b", lw=1.4)
        col = SEV.get(inv["anomaly"]["severity"], "#e8412c")
        ax.plot([c["value"]], [0], "o", ms=7, color=col, mec="white", mew=1.2, zorder=5)
        ax.set_xlim(lo - (hi - lo) * 0.05, hi + (hi - lo) * 0.05)
        ax.set_ylim(-0.6, 0.6)
        ax.set_yticks([])
        ax.tick_params(axis="x", labelsize=6.5, length=2)
        for sp in ("left", "right", "top"):
            ax.spines[sp].set_visible(False)
        ax.set_title(f"{c['label']} ({c['unit']}) — {c['nature']}", fontsize=7, loc="left", pad=2)
    fig.tight_layout(h_pad=0.6)
    return _img(fig, width_mm)


def pettitt(values: np.ndarray, years: list[int], alpha: float = 0.01) -> dict:
    """Pettitt (1979) change-point test on an annual series (non-parametric)."""
    x = np.asarray(values, dtype=float)
    n = len(x)
    if n < 6:
        return {"significant": False}
    sgn = np.sign(x[:, None] - x[None, :])
    U = np.array([sgn[: t + 1, t + 1:].sum() for t in range(n - 1)])
    t = int(np.argmax(np.abs(U)))
    K = float(np.abs(U[t]))
    p = float(min(1.0, 2 * np.exp(-6 * K ** 2 / (n ** 3 + n ** 2))))
    before, after = x[: t + 1].mean(), x[t + 1:].mean()
    return {"significant": p < alpha, "p": p, "change_year": years[t + 1], "mean_before": float(before), "mean_after": float(after),
            "shift_pct": float((after - before) / before * 100) if before else 0.0}


# ----------------------------------------------------------------------------- report
def build_assessment(res: dict, aoi: dict, lay: dict) -> tuple[str, str, int]:
    from ..main import anomaly_investigation, event_extents, event_locations
    rid = uuid.uuid4().hex[:12]
    path = REPORTS_DIR / f"assessment_{res['run_id']}_{rid}.pdf"
    ctx = _context(res, aoi)
    ga, flagged = ctx["ga"], ctx["flagged"]
    n = len(ctx["recs"])
    n_anom = len(flagged)
    n_ext = sum(r["severity"] == "extreme" for r in flagged)
    an = res["anomaly"]
    total_area = float(ga["area_true"].sum())
    built = thematic.builtup_assessment(aoi, ctx["anom_ids"])
    generated = datetime.now(timezone.utc).strftime("%d %b %Y %H:%M UTC")
    story = []

    # ---------------- page 1 — executive assessment
    story.append(Paragraph(f"{aoi['name']}", ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=17, leading=21, textColor=INK)))
    story.append(Paragraph(f"{res['region']['name']}, India · assessment period {res['period']['label']} · generated {generated} · "
                           f"run {res['run_id']} · dataset {res['dataset_version']}", S))
    story.append(Spacer(1, 5))
    fig, zoom = assessment_map(res, aoi, ctx, lay)
    w_in, h_in = fig.get_size_inches()
    story.append(_img(fig, min(PAGE_W, 128 * w_in / h_in), dpi=240))
    story.append(Paragraph("Map: Esri World Imagery basemap with the thematic layers enabled at export. Numbered circles mark the representative "
                           "location of each anomalous catchment (ranked by score); the whole outlined catchment is the anomaly, not the point.", S))
    story.append(Spacer(1, 6))
    story.append(_kpis([("Catchments assessed", f"{n}"), ("Anomalous", f"{n_anom}"), ("Extreme", f"{n_ext}"),
                        ("Share anomalous", f"{(n_anom / n * 100 if n else 0):.0f}%"), ("Area analysed", f"{total_area:,.0f} km²")]))
    story.append(Paragraph("Executive summary", H2))
    worst = flagged[0] if flagged else None
    drivers = {}
    for r in flagged:
        for c in r["contributors"][:2]:
            drivers[c["label"]] = drivers.get(c["label"], 0) + 1
    top_drv = ", ".join(k.lower() for k, _ in sorted(drivers.items(), key=lambda kv: -kv[1])[:3])
    story.append(Paragraph(
        f"<b>What was investigated.</b> HillScope compared the environmental profile of the {n} HydroBASINS hill catchments in "
        f"{aoi['name']} ({aoi['area_km2']:,.0f} km²) — rainfall regime ({res['period']['label']}), terrain, land surface and estimated "
        f"response proxies — with all {len(res['assignments'])} hill catchments of {res['region']['name']} using unsupervised machine learning "
        f"({an['primary_name']}, Local Outlier Factor and a peer comparison within behaviour groups).", B))
    story.append(Spacer(1, 3))
    story.append(Paragraph(
        f"<b>What was found.</b> {n_anom} of {n} catchments ({(n_anom / n * 100 if n else 0):.0f}%) show unusual environmental behaviour"
        + (f", {n_ext} of them extreme. The highest-scoring is catchment {worst['catchment_id']}." if worst else ".")
        + (f" The features that most often set them apart are {top_drv}." if top_drv else "")
        + f" Built-up land covers {built['builtup_km2']:.2f} km² of the area ({built['builtup_share'] * 100:.1f}%), of which "
        f"{built['builtup_in_anomalous_km2']:.2f} km² lies inside anomalous catchments.", B))
    story.append(Spacer(1, 9))
    story.append(Paragraph(
        "<b>What it means.</b> These catchments deserve closer attention because they behave unlike comparable catchments. The assessment "
        "does not predict or confirm flash floods: an anomaly score measures unusualness of environmental features, not flood probability.", CALLOUT))

    # ---------------- page 2 — anomaly findings
    story.append(PageBreak())
    story.append(Paragraph("Anomaly findings", H1))
    story.append(Paragraph("<i>An anomalous catchment has environmental characteristics that differ from the reference population. "
                           "This does not establish that a flash flood will occur.</i>", B))
    story.append(Spacer(1, 5))
    if flagged:
        rows = [["#", "Catchment", "Location (lat, lon)", "Area", "Score", "Category", "Detector", "Behaviour group"]]
        for i, r in enumerate(flagged[:15], 1):
            row = ga[ga["catchment_id"] == r["catchment_id"]].iloc[0]
            rows.append([i, r["catchment_id"], f"{row['clat']:.3f}° N, {row['clon']:.3f}° E", f"{row['area_true']:.0f} km²",
                         f"{r['primary_score']:.3f}", SEV_LABEL[r["severity"]], an["primary_name"],
                         ctx["names"].get(ctx["asg"][r["catchment_id"]]["cluster"], "–")])
        story.append(_table(rows, [7, 22, 33, 16, 13, 25, 24, 42]))
        if len(flagged) > 15:
            story.append(Paragraph(f"{len(flagged) - 15} further anomalous catchments are listed in the run data.", S))
        story.append(Paragraph("Why these catchments stand out", H2))
        for r in flagged[:2]:
            story.append(Paragraph(explain(r, res, ctx), B))
            story.append(Spacer(1, 4))
        inv = anomaly_investigation(res["run_id"], flagged[0]["catchment_id"])
        story.append(KeepTogether([Paragraph(f"Catchment {flagged[0]['catchment_id']} compared with its {inv['peer_count']} peers", H2),
                                   peer_chart(inv),
                                   Paragraph("Grey bar: peer range (10th–90th percentile; darker 25th–75th); black tick: peer median; "
                                             "coloured dot: this catchment.", S)]))
    else:
        story.append(Paragraph("No catchment in this area exceeds the fixed anomaly threshold for this run.", CALLOUT))

    # ---------------- page 3 — environmental assessment
    story.append(PageBreak())
    story.append(Paragraph("Environmental assessment", H1))
    story.append(Paragraph("Values are catchment means for the assessment area unless stated. Nature of each value is shown in brackets.", S))
    is_an = ga["catchment_id"].isin(ctx["anom_ids"])

    def stat(col, d=0, unit=""):
        if col not in ga.columns:
            return "–", "–", "–"
        v = ga[col].astype(float)
        return _fmt(v.mean(), d, unit), _fmt(v[is_an].mean() if is_an.any() else None, d, unit), _fmt(v[~is_an].mean() if (~is_an).any() else None, d, unit)

    g_rain = layers._chirps_grids(ctx["region"], res["period"])
    from rasterio.transform import Affine
    t = Affine(*g_rain["transform"])
    from rasterio.features import rasterize
    m_in = rasterize([(shape(aoi["geometry"]), 1)], out_shape=g_rain["mean"].shape, transform=t, fill=0, dtype="uint8", all_touched=True).astype(bool)
    yearly = np.array([np.nanmean(a[m_in]) for a in g_rain["annual"]])
    years = [int(y) for y in g_rain["years"]]
    clim = float(np.nanmean(yearly))
    dev = (yearly - clim) / clim * 100
    rows = [["Indicator", "Area mean", "Anomalous", "Other", "Nature"]]
    for lab, col, d, unit, nat in [("Annual rainfall", "rain_annual", 0, "mm", "observed (CHIRPS)"),
                                   ("Max 1-day rainfall", "rx1day", 0, "mm", "observed (CHIRPS)"),
                                   ("Max 3-day rainfall", "rx3day", 0, "mm", "observed (CHIRPS)"),
                                   ("Monsoon share", "monsoon_share", 2, "", "observed (CHIRPS)")]:
        rows.append([lab, *stat(col, d, unit), nat])
    story.append(Paragraph("Rainfall", H2))
    story.append(_table(rows, [48, 30, 30, 30, 44]))
    wet, dry = years[int(np.argmax(dev))], years[int(np.argmin(dev))]
    story.append(Paragraph(f"Area-mean annual rainfall (CHIRPS, 0.05° pixels) averaged {clim:,.0f} mm over {years[0]}–{years[-1]}. "
                           f"The wettest year was {wet} ({dev.max():+.0f}% vs the period mean) and the driest {dry} ({dev.min():+.0f}%). "
                           f"Deviations are relative to the period mean, the documented baseline.", B))
    fig, ax = plt.subplots(figsize=(7.0, 1.8))
    ax.bar(years, dev, color=["#2b8cbe" if v >= 0 else "#bf812d" for v in dev], width=0.75)
    ax.axhline(0, color="#333", lw=0.6)
    ax.set_ylabel("% vs mean", fontsize=7)
    ax.tick_params(labelsize=6.5)
    for sp in ("right", "top"):
        ax.spines[sp].set_visible(False)
    ax.set_title("Annual rainfall deviation, area mean (CHIRPS)", fontsize=7.5, loc="left")
    ax.set_xticks(years[::2])
    ax.set_xticklabels([str(y) for y in years[::2]])
    story.append(_img(fig, PAGE_W * 0.9))
    hom = pettitt(yearly, years)
    if hom["significant"]:
        story.append(Paragraph(
            f"<b>Data-quality warning.</b> The area-mean CHIRPS series shows a statistically significant step change around "
            f"{hom['change_year']} (Pettitt test p = {hom['p']:.3g}; mean {hom['mean_before']:,.0f} mm/yr before vs {hom['mean_after']:,.0f} mm/yr after, "
            f"{hom['shift_pct']:+.0f}%). A shift this abrupt is more likely an inhomogeneity in the gridded product (e.g. changes in station "
            f"inputs) than a climate signal. Rainfall features averaged over the full period mix both regimes; interpret rainfall-driven "
            f"anomalies with caution and compare the 2001–2010 and 2011–2020 periods.", CALLOUT))
    story.append(Paragraph("Terrain", H2))
    rows = [["Indicator", "Area mean", "Anomalous", "Other", "Nature"]]
    for lab, col, d, unit, nat in [("Mean elevation", "elev_mean", 0, "m", "remotely sensed (Copernicus GLO-90)"),
                                   ("Elevation range", "elev_range", 0, "m", "remotely sensed"),
                                   ("Mean slope", "slope_mean", 1, "°", "remotely sensed"),
                                   ("Melton ruggedness", "melton", 2, "", "derived"),
                                   ("Time of concentration", "tc_kirpich_h", 2, "h", "estimated (not measured)")]:
        rows.append([lab, *stat(col, d, unit), nat])
    story.append(_table(rows, [48, 30, 30, 30, 44]))
    sc = thematic.classified_terrain(ctx["region"], "slope", aoi)[1]["classes"]
    story.append(Paragraph("Slope classes over the area (90 m pixels): " + ", ".join(f"{c['label']} {c['share'] * 100:.0f}%" for c in sc) + ".", B))
    story.append(Paragraph("Soil", H2))
    sm = stat("era5_soil_moisture_mean", 2, "m³/m³")
    story.append(Paragraph(f"Monsoon (JJAS) topsoil moisture averages {sm[0]} (anomalous catchments {sm[1]}, others {sm[2]}). "
                           f"Source: ERA5-Land reanalysis via Open-Meteo, 0.25° sample cells, JJAS 2018–2020 — model-derived. "
                           f"Topsoil clay {stat('soil_clay', 1, '%')[0]} and sand {stat('soil_sand', 1, '%')[0]} (SoilGrids 2.0, model-derived).", B))
    story.append(Paragraph("Settlements", H2))
    per = {p["catchment_id"]: p for p in built["per_catchment"]}
    top_bu = sorted([per[c] for c in ctx["anom_ids"] if c in per], key=lambda p: -p["builtup_km2"])[:5]
    story.append(Paragraph(f"Built-up land (ESA WorldCover 2021, {built['resolution_m']} m pixels): <b>{built['builtup_km2']:.2f} km²</b> "
                           f"({built['builtup_share'] * 100:.1f}% of the area); <b>{built['builtup_in_anomalous_km2']:.2f} km²</b> lies inside anomalous "
                           "catchments. This is settlement exposure to unusual catchment behaviour — land-cover pixels, not building footprints "
                           "and not house-level flood risk.", B))
    if top_bu:
        rows = [["Anomalous catchment", "Catchment area", "Built-up area", "Built-up share"]]
        rows += [[p["catchment_id"], f"{p['area_km2']:.1f} km²", f"{p['builtup_km2']:.3f} km²", f"{p['builtup_share'] * 100:.2f}%"] for p in top_bu]
        story.append(_table(rows, [46, 44, 44, 48]))

    # ---------------- page 4 — historical evidence
    story.append(PageBreak())
    story.append(Paragraph("Historical evidence", H1))
    story.append(Paragraph("Recorded flood events within or overlapping the assessment area. Records come from the India Flood Inventory (IMD-based, "
                           "located to districts) and the Dartmouth Flood Observatory (large-event extents). They are independent of the model "
                           "and were never used to fit it.", B))
    loc = event_locations(res["region"]["id"], 2001, 2023, False, aoi["aoi_id"])
    ext = event_extents(res["region"]["id"], aoi["aoi_id"])
    inv_all = anomaly_investigation(res["run_id"], flagged[0]["catchment_id"]) if flagged else None
    rows = [["Location", "Date(s)", "Source", "Classification", "Spatial uncertainty"]]
    ev_rows = []
    for f in loc["features"]:
        p = f["properties"]
        if p["kind"] == "ifi":
            if sum(1 for r_ in ev_rows if r_[2] == "IFI v3 (IMD)") >= 8:
                continue
            ev_rows.append([p["label"], f"{p['count']} records; latest {', '.join(p['latest'][-2:])}", "IFI v3 (IMD)",
                            f"{p['flash']} flash / cloudburst" if p["flash"] else "flood / heavy rain", f"district (±{p['uncertainty_km']:.0f} km)"])
    for f in sorted(ext["features"], key=lambda f: f["properties"]["date"], reverse=True)[:6]:
        p = f["properties"]
        ev_rows.append([f"DFO extent ({p['area_km2']:,.0f} km²)", f"{p['date']} – {p['end']}", "Dartmouth Flood Observatory", p["cause"] or "–", "regional extent"])
    if ev_rows:
        story.append(Spacer(1, 4))
        story.append(_table(rows + ev_rows, [42, 40, 34, 34, 32]))
    else:
        story.append(Paragraph("No recorded events overlap this area in the archives used.", CALLOUT))
    # spatial overlap with anomalous catchments
    gan = ctx["g"][ctx["g"]["catchment_id"].isin(ctx["anom_ids"])]
    n_ext_overlap = 0
    if ext["features"] and len(gan):
        ge = gpd.GeoDataFrame.from_features(ext["features"], crs="EPSG:4326")
        n_ext_overlap = int(sum(ge.intersects(geom_).any() for geom_ in gan.geometry))
    dist_with = {res_a["district"] for res_a in res["assignments"] if res_a["catchment_id"] in ctx["anom_ids"]}
    ifi_d = [f["properties"] for f in loc["features"] if f["properties"]["kind"] == "ifi"]
    covered = [p for p in ifi_d if p["label"].replace(" district", "") in dist_with]
    story.append(Paragraph("Spatial overlap with anomalous catchments", H2))
    story.append(Paragraph(
        f"{len(covered)} of {len(ifi_d)} districts with IFI records contain anomalous catchments; {n_ext_overlap} of {len(gan)} anomalous "
        f"catchments intersect at least one mapped DFO extent. Because IFI records are located only to districts and DFO extents are regional, "
        f"this overlap is coarse. <b>Overlap is not evidence of prediction accuracy or causation</b>, and the absence of records does not "
        f"mean a catchment is safe.", B))
    if inv_all and inv_all["events"]:
        story.append(Paragraph(f"Records in the district of the highest-scoring catchment ({inv_all['district']})", H2))
        rows = [["Date", "Cause", "Flash / cloudburst"]] + [[e["start_date"], e["cause"][:110], "yes" if e["flash_type"] else "no"] for e in inv_all["events"][:6]]
        story.append(_table(rows, [30, 120, 32]))

    # ---------------- page 5 — methodology & limitations
    story.append(PageBreak())
    story.append(Paragraph("Methodology and limitations", H1))
    pre = res["preprocessing"]
    sel = res["selected"]
    steps = [
        ("Data acquisition", "Real datasets were downloaded once and cached with provenance (source, retrieval time, checksum): HydroBASINS L12 "
         "catchments, Copernicus GLO-90 DEM, CHIRPS v2.0 daily rainfall, ERA5/ERA5-Land, ESA WorldCover 2021, SoilGrids 2.0, HydroRIVERS."),
        ("Feature engineering", f"{len(res['features'])} features per catchment after redundancy pruning (rainfall regime and extremes, terrain form, "
         "land surface, soil, and estimated response proxies). Rainfall indices use only days inside the assessment period."),
        ("Missing data", f"Features with > 20 % missing values are dropped; remaining gaps are median-imputed ({sum(pre.get('imputed_counts', {}).values()) if isinstance(pre.get('imputed_counts'), dict) else 0} values). "
         "Catchments with > 20 % imputed features are reported as insufficient evidence."),
        ("Unsupervised learning", f"Behaviour groups: {res['algorithm_name']} ({', '.join(f'{k}={v}' for k, v in sel['params'].items())}), selected from five "
         f"algorithms by silhouette ({_fmt(sel['metrics'].get('silhouette'), 3)}), Davies–Bouldin and bootstrap stability ({_fmt(sel['metrics'].get('stability'), 2)})."),
        ("Anomaly scoring", f"{an['primary_name']} (primary), Local Outlier Factor and a robust peer comparison within behaviour groups. "
         f"Thresholds were fixed in advance: {an['rules']['isolation_forest_flag']}; severity from the score percentile (≥ 0.99 extreme, ≥ 0.95 high)."),
        ("Model selection", "Uses internal criteria only. Historical flood records are never used for fitting, thresholds or selection."),
        ("Historical validation", "Post-hoc association of recorded events with groups and anomalies, in the same period and in later years."),
        ("Elevation-band baseline", f"A simple grouping by elevation tertiles is evaluated identically (silhouette {_fmt(res['baseline']['metrics'].get('silhouette'), 3)}) "
         "to test whether the behavioural features add information beyond elevation."),
    ]
    story.append(_table([["Step", "What was done"]] + [[a, b] for a, b in steps], [38, 144], zebra=True))
    story.append(Paragraph("Important limitations", H2))
    for i, txt in enumerate([
        "The system identifies unusual catchment behaviour.", "It does not predict flash floods.", "It does not confirm actual flood occurrence.",
        "Catchment-level anomaly scores are not pixel-level flood predictions; the whole catchment is the unit.",
        "Estimated runoff proxies (time of concentration, rapid-response proxy) are not observed discharge — no gauge data were available.",
        "Historical event associations do not establish causation; IFI records are district-level and DFO extents are regional.",
        "CHIRPS (~5.5 km) under-resolves convective cloudbursts and its series is checked for step changes (Pettitt test); ERA5-Land soil moisture is coarse model output.",
        "WorldCover built-up pixels indicate settlement exposure, not buildings or house-level risk."], 1):
        story.append(Paragraph(f"{i}. {txt}", B))
    story.append(Paragraph("Data sources and licences", H2))
    rows = [["Dataset", "Provider", "Licence", "Nature"]]
    rows += [[d["name"], d["provider"], d["license"], d["nature"]] for d in catalog.DATASETS if d["id"] != "discharge"]
    rows += [["Esri World Imagery (map background)", "Esri, Maxar, Earthstar Geographics", "Esri terms of use, attribution", "remotely sensed"],
             ["GeoNames (town names)", "GeoNames", "CC BY 4.0", "gazetteer"]]
    story.append(_table(rows, [58, 52, 42, 30]))

    meta = {"aoi": aoi["name"], "run": res["run_id"], "rid": rid}

    def deco(c, d):
        c.saveState()
        c.setFillColor(NAVY)
        c.rect(0, A4[1] - 15 * mm, A4[0], 15 * mm, fill=1, stroke=0)
        c.setFillColor(colors.HexColor("#9be22d"))
        c.rect(0, A4[1] - 15.6 * mm, A4[0], 0.6 * mm, fill=1, stroke=0)
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 11)
        c.drawString(14 * mm, A4[1] - 9.3 * mm, "HILLSCOPE AI")
        c.setFont("Helvetica", 8.5)
        c.drawString(43 * mm, A4[1] - 9.3 * mm, "CATCHMENT BEHAVIOUR ASSESSMENT")
        c.drawRightString(A4[0] - 14 * mm, A4[1] - 9.3 * mm, meta["aoi"][:60])
        c.setStrokeColor(RULE)
        c.line(14 * mm, 12 * mm, A4[0] - 14 * mm, 12 * mm)
        c.setFillColor(MUTED)
        c.setFont("Helvetica", 6.8)
        c.drawString(14 * mm, 8 * mm, f"Report {meta['rid']} · run {meta['run']} · Unsupervised assessment — not a flood forecast · imagery © Esri")
        c.drawRightString(A4[0] - 14 * mm, 8 * mm, f"Page {d.page}")
        c.restoreState()

    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm, topMargin=21 * mm, bottomMargin=17 * mm,
                            title=f"HillScope assessment — {aoi['name']}", author="HillScope AI")
    pages = {"n": 0}

    def deco_count(c, d):
        pages["n"] = d.page
        deco(c, d)

    doc.build(story, onFirstPage=deco_count, onLaterPages=deco_count)
    return rid, str(path), pages["n"]
