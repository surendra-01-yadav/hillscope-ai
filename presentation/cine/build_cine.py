"""HillScope AI — cinematic, animated, interactive deck (26 slides). All numbers come from the project's stored
runs and the previous deck; maps are drawn from real HydroBASINS / geoBoundaries geometry and the Copernicus DEM."""
import json
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from kit import *  # noqa: F401,F403
from kit import A, G, M, GEO, HERE, PRES, Deck, Proj, W, H  # noqa: F401

PEER = json.loads((PRES / "assets" / "peer_4120725690.json").read_text(encoding="utf-8"))
OUT = HERE / "build"
OUT.mkdir(exist_ok=True)
d = Deck()
VIDEO_COVER = str(HERE / "media" / "loop_himalaya.mp4")
VIDEO_END = str(HERE / "media" / "loop_tehri.mp4")
WALK = str(PRES / "assets" / "media" / "walkthrough_tehri.mp4")


def AUTO(n, shape, fx="fade", at=0.0, dur=0.6, **k):
    d.anim(n, shape, fx, "with", delay=at, dur=dur, **k)


def CLICK(n, shape, fx="fade", dur=0.5, **k):
    d.anim(n, shape, fx, "click", dur=dur, **k)


def WITH(n, shape, fx="fade", dur=0.5, delay=0.0, **k):
    d.anim(n, shape, fx, "with", delay=delay, dur=dur, **k)


def AFTER(n, shape, fx="fade", dur=0.5, delay=0.0, **k):
    d.anim(n, shape, fx, "after", delay=delay, dur=dur, **k)


def video_slot(s, n, file, name="bg_video", x=0, y=0, w=W, h=H, bg=True, loop=True):
    box(s, name, x, y, w, h, fill=NAVY, shape=MSO_SHAPE.RECTANGLE)
    d.spec["videos"].append({"slide": n, "slot": name, "file": file, "bg": bg, "loop": loop})


ACT = {1: "Introduction", 2: "Data & method", 3: "Live demonstration", 4: "Results & evaluation"}
UKB = None


def bounds_of(rings_list, pad=0.05):
    xs = [p[0] for rings in rings_list for r in rings for p in r]
    ys = [p[1] for rings in rings_list for r in rings for p in r]
    return (min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad)


UKB = bounds_of([GEO["states"]["uttarakhand"]])
TEHRI_B = GEO["tehri"]["image_bounds"]
EXT_ID = next(c["id"] for c in GEO["tehri"]["catchments"] if c["severity"] == "extreme")


def centroid(rings):
    pts = rings[0]
    return sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)


# ---------------------------------------------------------------------- reusable map builders
def tehri_map(s, frame_bounds, x, y, w, h, show_c=True, show_rivers=True, sev_fill=True, prefix="!!tehri"):
    pj = Proj(frame_bounds, x, y, w, h)
    rx, ry, rw, rh = pj.rect(TEHRI_B)
    pic(s, f"{prefix}_hill", G / "hillshade_tehri.png", rx, ry, w=rw, h=rh)
    g = None
    if show_c:
        g = group(s, f"{prefix}_c")
        for c in GEO["tehri"]["catchments"]:
            sv = c["severity"]
            freeform(g.shapes, f"tc{c['id']}", c["rings"], pj, fill=SEV[sv] if sev_fill else None,
                     fill_alpha=(0.62 if sv != "normal" else 0.10) if sev_fill else None,
                     line_c="9FB4C8" if sv == "normal" else "FFFFFF", lw=0.5 if sv == "normal" else 0.9,
                     line_alpha=0.45 if sv == "normal" else 0.85)
    if show_rivers:
        rg = group(s, f"{prefix}_rv")
        for i, r in enumerate(GEO["rivers_tehri"]):
            polyline(rg.shapes, f"rv{i}", r["pts"], pj, color="4FB3FF", lw=0.6 + 0.35 * (r["order"] - 4), alpha=0.8)
    freeform(s.shapes, prefix, GEO["tehri"]["outline"], pj, line_c=LIME, lw=2.0)
    return pj, g


def all_catchments(s, pj, name="!!allmap", lw=0.3):
    return catchments_group(s, name, pj, colors={"uttarakhand": "1F6FB0", "himachal": "1E8A6E"}, line_c="9FD8E8",
                            lw=lw, line_alpha=0.45, fill_alpha=0.30)


# ====================================================================== 1 COVER
s, n = d.slide()
video_slot(s, n, VIDEO_COVER)
pic(s, "grad", M / "grad_left.png", 0, 0, w=W, h=H)
pic(s, "grad_b", M / "grad_bottom.png", 0, 0, w=W, h=H)
txt(s, "coords", 0.8, 0.5, 8, 0.3, "28.6°N – 33.3°N   ·   75.5°E – 81.2°E   ·   UTTARAKHAND · HIMACHAL PRADESH", size=10,
    color=MUTED, font=MONO, char=1)
txt(s, "kicker", 0.8, 1.95, 9, 0.35, "UNSUPERVISED GEOSPATIAL INTELLIGENCE  ·  WESTERN HIMALAYA", size=12, color=CYAN,
    font=HEAD, char=3)
txt(s, "!!brand", 0.8, 2.3, 9, 1.3, "HILLSCOPE AI", size=72, font=HEAD, char=6)
line(s, "rule", 0.85, 3.72, 3.2, 3.72, color=CYAN, w=1.25)
txt(s, "subtitle", 0.8, 3.9, 7.4, 1.2, "Which Himalayan valleys behave alike — and which ones don't?", size=26,
    font=LIGHT, line=1.05)
txt(s, "presenter", 0.8, 5.25, 7, 0.35, "[Presenter name]  ·  [Department, Institution]  ·  [Date]", size=12,
    color=MUTED)
ACTS = [("I", "Introduction", 2), ("II", "Data & method", 5), ("III", "Live demo", 14), ("IV", "Results", 20)]
for i, (r, t, tgt) in enumerate(ACTS):
    b = box(s, f"act{i}", 0.8 + i * 2.45, 6.05, 2.3, 0.55, fill=PANEL, line=LINE, radius=0.5, alpha=0.75)
    label(b, [(f"{r}   ", {"font": NUM, "color": CYAN}), (t, {"font": HEAD})], size=13, align=PP_ALIGN.CENTER, margin=0.05)
    d.link(n, b.name, tgt)
AUTO(n, "coords", "fade", 0.4, 1.0)
AUTO(n, "kicker", "fade", 0.9, 0.8)
AUTO(n, "!!brand", "wipe", 1.3, 1.2, dir=4)
AUTO(n, "rule", "wipe", 2.3, 0.7, dir=4)
AUTO(n, "subtitle", "fade", 2.6, 1.0)
AUTO(n, "presenter", "fade", 3.3, 0.8)
for i in range(4):
    AUTO(n, f"act{i}", "rise", 3.6 + 0.15 * i, 0.6)
d.trans(n, 1793, 1.2)
d.notes(s, """
SAY: Good [morning]. This is HillScope AI. The question on the screen is the whole project in one line: which
Himalayan valleys behave alike, and which ones don't?
UNDERSTAND: this is about understanding catchment behaviour, not forecasting floods.
VISUAL: the moving background is real Esri satellite imagery of the Himalayan front with contour lines computed
from the Copernicus 90 m elevation model.
INTERACTIVE: the four buttons jump to each act of the talk.
NEXT: "Let's start with why this is hard."
""")

# ====================================================================== 2 THE PROBLEM
s, n = d.slide()
bg_kenburns(d, s, n, M / "sat_himalaya.jpg", name="bg_sat", darken=0.55, drift=(-0.045, -0.03), dur=20)
bg_contours(d, s, n, img="contours_soft.png", drift=(0.025, 0.015), dur=18)
kicker(s, "Act I  ·  The problem")
title(s, "Fast water, steep valleys, almost no measurements", w=7.2, size=30)
pj = Proj(TEHRI_B, 7.55, 0.6, 5.4, 6.0)
pnl = box(s, "terrain_panel", 7.45, 0.55, 5.6, 6.15, fill=BG, line=LINE, radius=0.02, alpha=0.55)
rx, ry, rw, rh = pj.rect(TEHRI_B)
pic(s, "terrain", G / "hillshade_tehri.png", rx, ry, w=rw, h=rh)
gb = group(s, "tehri_bounds")
for c in GEO["tehri"]["catchments"]:
    freeform(gb.shapes, f"b{c['id']}", c["rings"], pj, line_c=CYAN, lw=0.6, line_alpha=0.75)
rg = group(s, "rain")
rnd = random.Random(11)
for i in range(46):
    x0 = rnd.uniform(7.7, 12.8)
    y0 = rnd.uniform(0.7, 3.2)
    line(s, f"r{i}", x0, y0, x0 - 0.06, y0 + 0.32, color="9AD7FF", w=0.9, alpha=0.55, group=rg)
d.anim(n, "rain", "path", "with", dur=1.4, path="M 0 0 L -0.01 0.32 E", repeat=9999, bg=True)
txt(s, "terrain_cap", 7.6, 6.32, 5.3, 0.3, "Tehri sub-basin: 48 HydroBASINS catchments on Copernicus GLO-90 terrain · "
    "rain streaks are illustrative", size=9, color=MUTED)
PTS = [("1", "Small, steep catchments react within hours", "Flash floods concentrate in small basins and are rarely "
        "measured as they happen.", "Gaume et al. 2009 · Borga et al. 2011"),
       ("2", "Cloudburst rain slips past the gauges", "Short convective bursts are poorly sampled in the Indian "
        "Himalaya.", "Dimri et al. 2017"),
       ("3", "Records only say which district", "Most hill-state flood records are located to a district, not a "
        "valley.", "Saharia et al. 2021 · India Flood Inventory")]
for i, (k, t, dsc, src) in enumerate(PTS):
    y = 2.15 + i * 1.45
    txt(s, f"p{i}", 0.6, y, 6.6, 1.35, [[(k + "  ", {"font": NUM, "color": CYAN, "size": 20}),
        (t, {"font": HEAD, "size": 18})], [(dsc, {"size": 14, "color": MUTED})], [(src, {"size": 10, "color": DIM})]])
AUTO(n, "terrain_panel", "fade", 0.2, 0.8)
AUTO(n, "terrain", "fade", 0.4, 1.2)
AUTO(n, "tehri_bounds", "wipe", 1.2, 1.6, dir=1)
AUTO(n, "terrain_cap", "fade", 2.4, 0.6)
for i in range(3):
    CLICK(n, f"p{i}", "wipe", 0.6, dir=4)
nav(d, s, n)
footer(s, n, ACT[1])
d.trans(n, 3849, 1.2)
d.notes(s, """
SAY: Monsoon cloudbursts fall on very steep, narrow valleys. Water can arrive within hours. On the right is a real
piece of the Himalaya — the Tehri sub-basin — with its 48 catchment boundaries drawing themselves on the terrain.
CLICK x3: the three reasons it's hard: small fast catchments, rain the gauges miss, records only by district.
UNDERSTAND: we can't simply train a flood predictor — the labels don't exist at catchment scale.
CLARIFY: the falling rain is an illustration; the terrain and boundaries are real data.
NEXT: "So we ask a different question."
""")

# ====================================================================== 3 CORE QUESTION
s, n = d.slide()
bg_grid(d, s, n)
bg_glow(d, s, n, "blue", x=-2.5, y=2.5, size=8, drift=(0.08, -0.05))
bg_particles(d, s, n, count=12, seed=5)
kicker(s, "Act I  ·  The core question", y=1.0)
txt(s, "question", 0.6, 1.35, 12.1, 1.6, [[("Which catchments behave ", {}), ("alike", {"color": TEAL}),
    (" — and which behave ", {}), ("unusually", {"color": RED}), (" compared with their peers?", {})]], size=34,
    font=LIGHT, line=1.05)
peers = [c for c in GEO["tehri"]["catchments"] if c["severity"] == "normal"][:6]
row = peers[:3] + [next(c for c in GEO["tehri"]["catchments"] if c["id"] == EXT_ID)] + peers[3:6]
for i, c in enumerate(row):
    b = bounds_of([c["rings"]], pad=0.004)
    pj = Proj(b, 0.85 + i * 1.75, 3.55, 1.45, 1.45)
    odd = c["id"] == EXT_ID
    freeform(s.shapes, f"cat{i}", c["rings"], pj, fill=RED if odd else TEAL, fill_alpha=0.35 if odd else 0.22,
             line_c=RED if odd else TEAL, lw=1.4)
    txt(s, f"cl{i}", 0.75 + i * 1.75, 5.1, 1.65, 0.3, c["id"], size=9, color=MUTED, font=MONO, align=PP_ALIGN.CENTER)
txt(s, "alike", 0.6, 5.55, 5.0, 0.8, [[("Alike", {"font": HEAD, "color": TEAL, "size": 16})],
    [("similar terrain, rain and surface → one behaviour group", {"size": 13, "color": MUTED})]])
txt(s, "odd", 7.2, 5.55, 5.5, 0.8, [[("Unusual", {"font": HEAD, "color": RED, "size": 16})],
    [("far from its own peers on several measured features", {"size": 13, "color": MUTED})]], align=PP_ALIGN.RIGHT)
txt(s, "realnote", 0.6, 6.45, 12, 0.3, "Real catchment outlines from the Tehri run; the red one is catchment 4120725690.",
    size=10, color=DIM)
AUTO(n, "kicker", "fade", 0.2, 0.6)
AUTO(n, "question", "fade", 0.5, 1.2)
for i in range(7):
    if i != 3:
        CLICK(n, f"cat{i}", "zoom", 0.4) if i == 0 else WITH(n, f"cat{i}", "zoom", 0.4, delay=0.08 * i)
        WITH(n, f"cl{i}", "fade", 0.4, delay=0.08 * i)
WITH(n, "alike", "fade", 0.5, delay=0.6)
CLICK(n, "cat3", "zoom", 0.5)
WITH(n, "cl3", "fade", 0.4)
AFTER(n, "cat3", "path", 0.9, path="M 0 0 L 0 0.045 E")
WITH(n, "odd", "fade", 0.6, delay=0.3)
AFTER(n, "cat3", "grow", 0.4, scale=112, reverse=True)
AFTER(n, "realnote", "fade", 0.4)
nav(d, s, n)
footer(s, n, ACT[1])
d.trans(n, 3855, 0.9)
d.notes(s, """
SAY: Instead of predicting floods, we ask: which catchments behave alike, and which ones are unusual compared with
their peers? These are real catchment outlines from the Tehri run.
CLICK 1: six ordinary catchments appear. CLICK 2: the red one — catchment 4120725690 — drops out of line.
UNDERSTAND: "unusual" means different from its peers on measured features. It does not mean dangerous.
NEXT: "Here's how the system answers that question end to end."
""")

# ====================================================================== 4 WHAT HILLSCOPE DOES (overview, clickable)
s, n = d.slide()
bg_grid(d, s, n)
bg_glow(d, s, n, "teal", x=7.5, y=-2.5, size=8)
bg_scan(d, s, n, dur=10)
kicker(s, "Act I  ·  Overview  —  click any stage")
title(s, "What HillScope AI does", size=32)
NODES = [("708", "hill catchments", "Uttarakhand + Himachal Pradesh", 5, TEAL),
         ("36", "features", "terrain · rain · surface · response", 7, CYAN),
         ("5", "clustering algorithms", "→ behaviour groups", 10, BLUE),
         ("3", "anomaly detectors", "→ unusual catchments", 12, AMBER),
         ("1", "evidence-based investigation", "peer deviations · report", 17, RED)]
pjm = Proj(GEO["frame"], 0.75, 1.75, 2.1, 1.75)
all_catchments(s, pjm, lw=0.15)
states_group(s, "!!states", pjm, lw=0.8)
for i, (big, t, sub, tgt, c) in enumerate(NODES):
    x = 0.6 + i * 2.5
    b = box(s, f"node{i}", x, 3.75, 2.25, 1.65, fill=PANEL, line=c, lw=1.2, radius=0.08, alpha=0.9)
    label(b, [[(big, {"font": NUM, "size": 34, "color": c})], [(t, {"font": HEAD, "size": 14})],
              [(sub, {"size": 11, "color": MUTED})]], margin=0.18)
    d.link(n, b.name, tgt)
    if i < 4:
        line(s, f"arr{i}", x + 2.27, 4.57, x + 2.48, 4.57, color=c, w=2, arrow=True)
pulse = box(s, "pulse", 0.55, 4.5, 0.15, 0.15, fill=CYAN, shape=MSO_SHAPE.OVAL)
disc = box(s, "disclaimer", 0.6, 5.85, 12.1, 0.62, fill=CRIMSON, alpha=0.18, line=RED, line_alpha=0.6, radius=0.3)
label(disc, [("Not a flood-forecasting or early-warning system.  ", {"font": HEAD, "color": TEXT}),
             ("It screens catchment behaviour and points to where evidence deserves a closer look.", {"color": MUTED})],
      size=13, margin=0.3)
AUTO(n, "kicker", "fade", 0.1, 0.5)
AUTO(n, "title", "fade", 0.3, 0.7)
AUTO(n, "!!allmap", "fade", 0.5, 0.9)
AUTO(n, "!!states", "fade", 0.7, 0.9)
for i in range(5):
    AUTO(n, f"node{i}", "rise", 1.0 + 0.45 * i, 0.5)
    if i < 4:
        AUTO(n, f"arr{i}", "wipe", 1.3 + 0.45 * i, 0.3, dir=4)
CLICK(n, "pulse", "fade", 0.2)
AFTER(n, "pulse", "path", 3.2, path=f"M 0 0 L {10.4 / W:.4f} 0 E")
for i in range(5):
    WITH(n, f"node{i}", "grow", 0.3, delay=0.62 * i + 0.05, scale=106, reverse=True)
AFTER(n, "pulse", "fade", 0.2, exit=True)
CLICK(n, "disclaimer", "wipe", 0.6, dir=4)
nav(d, s, n)
footer(s, n, ACT[1])
d.trans(n, 3894, 1.0)
d.notes(s, """
SAY: Here is the whole idea. 708 real hill catchments. For each, 36 features. Five clustering algorithms find
behaviour groups. Three detectors flag catchments that don't fit their group. And for any flag, an evidence-based
investigation: peer comparisons and a report.
CLICK 1: a pulse travels the pipeline. CLICK 2: the disclaimer — please read it aloud: this is not a forecast or warning system.
INTERACTIVE: every box is a link into that part of the talk; ☰ on any slide returns here.
NEXT: "Let's look at where those 708 catchments are."
""")

# ====================================================================== 5 STUDY AREA (morph from overview map)
s, n = d.slide()
bg_contours(d, s, n, img="contours_soft.png", drift=(0.02, 0.012), dur=20)
kicker(s, "Act II  ·  Geographic study area")
title(s, "Two Himalayan states, 708 hill catchments", size=30)
pj = Proj(GEO["frame"], 0.4, 1.35, 8.7, 5.55)
rx, ry, rw, rh = pj.rect(GEO["frame"])
pic(s, "hill", G / "hillshade_frame.png", rx, ry, w=rw, h=rh)
all_catchments(s, pj, lw=0.3)
dg = group(s, "districts")
for i, dd in enumerate(GEO["districts"]):
    freeform(dg.shapes, f"dist{i}", dd["rings"], pj, line_c="F5D08A", lw=0.6, line_alpha=0.6)
states_group(s, "!!states", pj, lw=1.8)
hot = {}
for rid, nm in (("uttarakhand", "hot_uk"), ("himachal", "hot_hp")):
    h = freeform(s.shapes, nm, GEO["states"][rid], pj, fill="FFFFFF", fill_alpha=0.0, line_c=None)
    hot[rid] = h
lx, ly = pj(79.6, 30.95)
txt(s, "lbl_uk", lx - 0.4, ly - 0.15, 2.2, 0.5, [[("UTTARAKHAND", {"font": HEAD, "size": 12, "char": 2})],
    [("322 catchments", {"size": 10, "color": MUTED})]])
lx, ly = pj(76.35, 32.95)
txt(s, "lbl_hp", lx - 0.2, ly - 0.2, 2.6, 0.5, [[("HIMACHAL PRADESH", {"font": HEAD, "size": 12, "char": 2})],
    [("386 catchments", {"size": 10, "color": MUTED})]])
STAT = [("708", "hill catchments", "HydroBASINS level 12 · mean elevation ≥ 500 m · area ≥ 10 km²", TEAL),
        ("25", "districts", "geoBoundaries ADM2 (dashed outlines)", AMBER),
        ("46", "sub-basins", "selectable areas in the application", CYAN)]
for i, (big, t, sub, c) in enumerate(STAT):
    b = box(s, f"st{i}", 9.45, 1.5 + i * 1.5, 3.3, 1.32, fill=PANEL, alpha=0.85, radius=0.08)
    label(b, [[(big, {"font": NUM, "size": 34, "color": c}), ("  " + t, {"font": HEAD, "size": 15})],
              [(sub, {"size": 11, "color": MUTED})]], margin=0.22)
tip = box(s, "tip", 9.45, 6.0, 3.3, 0.55, fill=PANEL2, radius=0.4)
label(tip, "Click a state on the map for details", size=11, color=CYAN, align=PP_ALIGN.CENTER)
for rid, nm, txt_ in (("uttarakhand", "info_uk", "Uttarakhand: 322 hill catchments retained of 386 level-12 basins "
                       "in the state window; 170 flood records, including 100 district-level IFI and 63 DFO."),
                      ("himachal", "info_hp", "Himachal Pradesh: 386 hill catchments; 149 flood records in "
                       "2001–2020 and 101 in 2021–2023 used for validation.")):
    ib = box(s, nm, 0.6, 6.35, 8.4, 0.55, fill=PANEL2, line=CYAN, radius=0.3)
    label(ib, txt_, size=11, margin=0.2)
    d.toggle(n, nm, f"hot_{'uk' if rid == 'uttarakhand' else 'hp'}")
AUTO(n, "kicker", "fade", 0.1, 0.5)
AUTO(n, "title", "fade", 0.2, 0.6)
AUTO(n, "hill", "fade", 0.6, 1.6)
AUTO(n, "districts", "wipe", 1.6, 1.4, dir=4)
AUTO(n, "lbl_uk", "fade", 2.4, 0.6)
AUTO(n, "lbl_hp", "fade", 2.6, 0.6)
for i in range(3):
    CLICK(n, f"st{i}", "fly", 0.5, dir=2) if i == 0 else AFTER(n, f"st{i}", "fly", 0.5, dir=2)
AFTER(n, "tip", "fade", 0.4)
nav(d, s, n)
footer(s, n, ACT[2])
d.trans(n, 3849, 1.3, morph=True)
d.notes(s, """
SAY: The mini map from the overview has grown into the study area. Uttarakhand on the right, Himachal Pradesh on the
left. Each small shape is a real HydroBASINS level-12 catchment — 708 in total. The terrain shading is computed from
the Copernicus 90-metre elevation model, and the dashed lines are the 25 districts.
CLICK: the three numbers appear.
INTERACTIVE: click a state to see its counts; click the banner to close it.
NEXT: "What data do we know about each catchment?"
""")

# ====================================================================== 6 DATA SOURCES (hub, clickable)
s, n = d.slide()
bg_grid(d, s, n)
bg_glow(d, s, n, "blue", x=3.2, y=0.5, size=7.5, drift=(0.05, 0.05))
kicker(s, "Act II  ·  Data sources  —  click a source")
title(s, "Eight open datasets — and two are kept aside", size=30)
hub = box(s, "hub", 5.25, 3.15, 2.4, 1.5, fill=PANEL, line=CYAN, lw=1.5, radius=0.5)
label(hub, [[("Feature matrix", {"font": HEAD, "size": 15})], [("per catchment", {"size": 11, "color": MUTED})]],
      align=PP_ALIGN.CENTER)
SRC = [("HydroBASINS L12", "catchment units", "Catchment polygons, area and topology (HydroSHEDS).", 1.6),
       ("Copernicus GLO-90", "terrain · 90 m", "Elevation, slope, relief, ruggedness, hypsometry.", 2.45),
       ("CHIRPS v2.0", "daily rain · 0.05°", "Rainfall regime and extremes, 2001–2020.", 3.3),
       ("ERA5 / ERA5-Land", "hourly rain · soil moisture", "Sub-daily intensity and monsoon soil moisture (reanalysis).", 4.15),
       ("ESA WorldCover", "land cover · 10 m", "Tree, grass, crop, built-up and bare/snow fractions.", 5.0),
       ("SoilGrids 2.0", "soil · 250 m", "Topsoil clay, sand and organic carbon (model-derived).", 5.85),
       ("HydroRIVERS", "drainage", "River network for drainage density and maps.", 6.7)]
for i, (t, sub, dsc, y) in enumerate(SRC):
    b = box(s, f"src{i}", 0.6, y - 0.32, 3.25, 0.66, fill=PANEL, line=LINE, radius=0.3, alpha=0.9)
    label(b, [(t, {"font": HEAD, "size": 12}), ("   " + sub, {"size": 10, "color": MUTED})], margin=0.2)
    line(s, f"cn{i}", 3.86, y, 5.25, 3.9, color=TEAL, w=1.0, alpha=0.6)
    ib = box(s, f"srcinfo{i}", 0.6, y + 0.36, 4.5, 0.42, fill=PANEL2, line=TEAL, radius=0.3)
    label(ib, dsc, size=10, margin=0.15)
    d.toggle(n, ib.name, b.name)
    dot = box(s, f"flow{i}", 3.8, y - 0.05, 0.1, 0.1, fill=CYAN, shape=MSO_SHAPE.OVAL)
    d.anim(n, dot.name, "path", "with", delay=0.3 * i, dur=2.4,
           path=f"M 0 0 L {(5.25 - 3.85) / W:.4f} {(3.9 - y) / H:.4f} E", repeat=9999, bg=True)
VAL = [("India Flood Inventory v3", "district-level records", "Used only after modelling, to test the groups and flags."),
       ("Dartmouth Flood Observatory", "regional extents", "Shown on maps as context; too coarse for the default statistics.")]
divider = line(s, "divider", 8.35, 1.55, 8.35, 6.6, color=AMBER, w=1.0, dash="dash", alpha=0.7)
txt(s, "valhead", 8.6, 1.6, 4.2, 0.6, [[("HELD BACK FOR VALIDATION", {"font": HEAD, "size": 11, "color": AMBER, "char": 2})],
    [("never used to build features or choose models", {"size": 11, "color": MUTED})]])
for i, (t, sub, dsc) in enumerate(VAL):
    b = box(s, f"val{i}", 8.6, 2.6 + i * 1.55, 4.15, 0.75, fill=PANEL, line=AMBER, lw=1, radius=0.3, alpha=0.9)
    label(b, [(t, {"font": HEAD, "size": 13}), ("   " + sub, {"size": 10, "color": MUTED})], margin=0.2)
    ib = box(s, f"valinfo{i}", 8.6, 3.4 + i * 1.55, 4.15, 0.5, fill=PANEL2, line=AMBER, radius=0.3)
    label(ib, dsc, size=10, margin=0.15)
    d.toggle(n, ib.name, b.name)
nod = box(s, "nodisch", 8.6, 5.75, 4.15, 0.62, fill=BG, line=LINE, radius=0.3)
label(nod, [("Gauged river discharge: ", {"font": HEAD, "color": RED}), ("not available (restricted access)", {"color": MUTED})],
      size=11, margin=0.2)
AUTO(n, "kicker", "fade", 0.1, 0.5)
AUTO(n, "title", "fade", 0.2, 0.6)
AUTO(n, "hub", "zoom", 0.6, 0.6)
for i in range(7):
    AUTO(n, f"src{i}", "fly", 0.9 + 0.12 * i, 0.5, dir=4)
    AUTO(n, f"cn{i}", "wipe", 1.2 + 0.12 * i, 0.5, dir=4)
CLICK(n, "divider", "wipe", 0.6, dir=1)
WITH(n, "valhead", "fade", 0.5, delay=0.3)
for i in range(2):
    AFTER(n, f"val{i}", "fly", 0.45, dir=2)
AFTER(n, "nodisch", "fade", 0.4)
nav(d, s, n)
footer(s, n, ACT[2])
d.trans(n, 3853, 0.9)
d.notes(s, """
SAY: Seven open datasets flow into the feature matrix — catchments, terrain, daily and hourly rain, soil moisture,
land cover, soil and rivers. The small moving dots show data flowing into the hub.
CLICK: the right side — flood records. They are deliberately held back. They never touch feature building or model
choice; we only use them afterwards to test what the model found. And there is no gauged discharge — it's restricted.
INTERACTIVE: click any source for a one-line description; click the description to close it.
NEXT: "From these sources we build 36 features."
""")

# ====================================================================== 7 FEATURE ENGINEERING (ecosystem)
s, n = d.slide()
bg_contours(d, s, n, img="contours_teal.png", drift=(-0.02, 0.015), dur=22, x=-0.8, y=-0.4, w=15.0)
box(s, "bg_dim", 0, 0, W, H, fill=BG, alpha=0.55, shape=MSO_SHAPE.RECTANGLE)
kicker(s, "Act II  ·  Feature engineering")
title(s, "36 numbers that describe how a catchment might behave", size=30)
FAM = [("Terrain", TEAL, ["area", "mean elevation", "elevation range", "mean slope", "slope variability", "steep fraction*",
                          "Melton ratio", "hypsometric integral", "drainage density", "compactness", "elongation"]),
       ("Rainfall regime", CYAN, ["annual rain", "Rx1day", "Rx3day", "Rx7day", "mean daily rain*", "wet-day intensity*",
                                  "50 mm days*", "wet-season CV", "annual CV", "7-day antecedent", "concentration index",
                                  "monsoon share"]),
       ("Surface", LIME, ["hourly rain P99", "hourly concentration", "soil moisture", "tree", "grass", "crop", "built-up",
                          "bare / snow", "clay", "sand", "organic carbon"]),
       ("Response proxies", AMBER, ["concentration time (est.)", "rapid-response (est.)"])]
cx = 0.6
for f, (name, col, feats) in enumerate(FAM):
    colw = [3.0, 3.35, 3.0, 2.5][f]
    hd = txt(s, f"fam{f}", cx, 1.75, colw, 0.4, name.upper(), size=12, color=col, font=HEAD, char=2)
    y = 2.2
    x = cx
    for j, ft in enumerate(feats):
        dropped = ft.endswith("*")
        lab = ft.rstrip("*")
        w = 0.3 + 0.083 * len(lab)
        if x + w > cx + colw:
            x = cx
            y += 0.44
        chip(s, f"f{f}_{j}", x, y, lab, color=DIM if dropped else TEXT, fill=BG if dropped else PANEL2,
             line_c=LINE if dropped else col, size=11, h=0.34, w=w)
        x += w + 0.08
    cx += colw + 0.25
txt(s, "legend", 0.6, 5.65, 8, 0.35, [("faded = 4 features later removed as near-duplicates (|ρ| > 0.9) in Uttarakhand  ·  "
    "est. = estimated, not measured", {})], size=11, color=MUTED)
howto = box(s, "howto", 0.6, 6.1, 12.1, 0.65, fill=PANEL, radius=0.3, alpha=0.9)
label(howto, [("How: ", {"font": HEAD, "color": CYAN}), ("zonal statistics over each catchment polygon from the raster "
               "grids; rainfall indices from 20 years of daily CHIRPS; response proxies from Hack's law and the Kirpich formula.", {})],
      size=12, margin=0.3)
AUTO(n, "kicker", "fade", 0.1, 0.5)
AUTO(n, "title", "fade", 0.2, 0.6)
for f, (_, _, feats) in enumerate(FAM):
    CLICK(n, f"fam{f}", "fade", 0.4)
    for j in range(len(feats)):
        WITH(n, f"f{f}_{j}", "zoom", 0.35, delay=0.05 * j)
CLICK(n, "legend", "fade", 0.5)
AFTER(n, "howto", "wipe", 0.6, dir=4)
nav(d, s, n)
footer(s, n, ACT[2])
d.trans(n, 2817, 0.9)
d.notes(s, """
SAY: Every catchment gets 36 numbers in four families. Terrain: how big, how high, how steep, how rugged. Rainfall
regime: totals, extremes like the wettest day, how concentrated the rain is in the monsoon. Surface: sub-daily
intensity, soil moisture, land cover, soil texture. And two response proxies — estimates of how fast water arrives.
CLICKS: each family assembles in turn.
CLARIFY: the proxies are estimates from Hack's law and the Kirpich formula, not measurements; the faded features are
dropped in the next step because they duplicate others.
NEXT: "Before any model sees these numbers, they are cleaned."
""")

# ====================================================================== 8 DATA PREPARATION (pipeline)
s, n = d.slide()
bg_grid(d, s, n)
bg_scan(d, s, n, dur=8)
kicker(s, "Act II  ·  Data preparation  —  click a stage")
title(s, "Cleaning the numbers before any model sees them", size=30)
STG = [("Raw data", "36 features × every catchment", "Values come straight from zonal statistics and rainfall indices."),
       ("Missing values", "regional median", "Rare gaps (partial raster coverage) are filled with the regional median and counted."),
       ("Log transform", "skewed features", "Features with skewness above 1 get log(1 + x) so a few big values don't dominate."),
       ("Correlation pruning", "|ρ| > 0.9 removed", "Pairs that say the same thing: keep the more interpretable one."),
       ("Robust scaling", "median & IQR", "Centre on the median, scale by the inter-quartile range — robust to outliers."),
       ("Winsorisation", "clip at ± 5", "Extreme scaled values are capped so one catchment cannot dominate distances.")]
for i, (t, sub, dsc) in enumerate(STG):
    x = 0.6 + i * 2.06
    b = box(s, f"stg{i}", x, 2.05, 1.86, 1.55, fill=PANEL, line=LINE, radius=0.1, alpha=0.95)
    label(b, [[(f"{i + 1}", {"font": NUM, "size": 20, "color": CYAN})], [(t, {"font": HEAD, "size": 14})],
              [(sub, {"size": 10, "color": MUTED})]], margin=0.15)
    ib = box(s, f"stginfo{i}", 0.6, 3.8, 12.1, 0.5, fill=PANEL2, line=CYAN, radius=0.3)
    label(ib, [(t + ":  ", {"font": HEAD, "color": CYAN}), (dsc, {})], size=12, margin=0.25)
    d.toggle(n, ib.name, b.name)
    if i < 5:
        line(s, f"pa{i}", x + 1.87, 2.83, x + 2.05, 2.83, color=CYAN, w=1.75, arrow=True)
for j in range(3):
    pk = box(s, f"pkt{j}", 0.5, 2.78, 0.12, 0.12, fill=AMBER, shape=MSO_SHAPE.OVAL)
    d.anim(n, pk.name, "path", "with", delay=1.1 * j, dur=3.3, path=f"M 0 0 L {12.15 / W:.4f} 0 E", repeat=9999, bg=True)
DROP = ["steep fraction", "mean daily rain", "wet-day intensity", "50 mm days"]
for i, f_ in enumerate(DROP):
    chip(s, f"drop{i}", 6.85 + (i % 2) * 2.05, 4.55 + (i // 2) * 0.45, f_, color=RED, fill=BG, line_c=RED, size=11, w=1.95)
res = box(s, "result", 0.6, 4.55, 5.9, 1.9, fill=PANEL, line=TEAL, lw=1.2, radius=0.08)
label(res, [[("Uttarakhand, 2001–2020", {"size": 12, "color": MUTED})],
            [("322", {"font": NUM, "size": 40, "color": TEAL}), (" catchments  ×  ", {"size": 16}),
             ("32", {"font": NUM, "size": 40, "color": TEAL}), (" features", {"size": 16})],
            [("model-ready matrix after pruning 4 near-duplicates", {"size": 12, "color": MUTED})]], margin=0.3)
txt(s, "droptitle", 6.85, 4.15, 4.2, 0.35, "removed as near-duplicates:", size=11, color=MUTED)
AUTO(n, "kicker", "fade", 0.1, 0.5)
AUTO(n, "title", "fade", 0.2, 0.6)
for i in range(6):
    AUTO(n, f"stg{i}", "zoom", 0.7 + 0.35 * i, 0.4)
    if i < 5:
        AUTO(n, f"pa{i}", "wipe", 0.95 + 0.35 * i, 0.25, dir=4)
CLICK(n, "droptitle", "fade", 0.3)
for i in range(4):
    WITH(n, f"drop{i}", "fade", 0.3, delay=0.1 * i)
AFTER(n, "stg3", "grow", 0.4, scale=110, reverse=True)
for i in range(4):
    AFTER(n, f"drop{i}", "fly", 0.4, exit=True, dir=3) if i == 0 else WITH(n, f"drop{i}", "fly", 0.4, exit=True, dir=3, delay=0.1 * i)
CLICK(n, "result", "fadedzoom", 0.6)
AFTER(n, "result", "grow", 0.4, scale=104, reverse=True)
nav(d, s, n)
footer(s, n, ACT[2])
d.trans(n, 3853, 0.9)
d.notes(s, """
SAY: Six cleaning steps, in order. Fill rare gaps, tame skewed features with a log, drop near-duplicate pairs, scale
robustly, and cap extremes. The amber packets show values flowing through.
CLICK 1: these four features duplicate others — the pruning stage pulses and they fall away.
CLICK 2: in Uttarakhand we end with 322 catchments × 32 features.
INTERACTIVE: click any stage for a one-line explanation.
NEXT: "Now the interesting part — how do you group things without labels?"
""")

# ====================================================================== 9–12 DOTS STORY (Morph chain)
rnd = random.Random(42)
CL = [((8.5, 3.2), TEAL), ((10.9, 4.9), BLUE), ((8.4, 5.45), VIOLET)]
NDOT = 33
scatter = [(rnd.uniform(6.8, 12.4), rnd.uniform(1.9, 6.3)) for _ in range(NDOT)]
member = [i % 3 for i in range(NDOT)]
clustered = []
for i in range(NDOT):
    (cx, cy), _ = CL[member[i]]
    a = rnd.uniform(0, 2 * math.pi)
    r = abs(rnd.gauss(0, 0.42))
    clustered.append((cx + r * math.cos(a), cy + r * 0.8 * math.sin(a)))
OUT_IDX = NDOT - 1


def dots(s, positions, colors, size=0.2, prefix="!!d"):
    for i, ((x, y), c) in enumerate(zip(positions, colors)):
        box(s, f"{prefix}{i}", x - size / 2, y - size / 2, size, size, fill=c, shape=MSO_SHAPE.OVAL, line="FFFFFF",
            lw=0.5, line_alpha=0.35)


# 9 — unsupervised learning explained
s, n = d.slide()
bg_glow(d, s, n, "blue", x=6.5, y=0.2, size=7.5, drift=(-0.04, 0.04))
bg_particles(d, s, n, count=10, area=(0.3, 0.6, 6, 6), seed=9)
kicker(s, "Act II  ·  Unsupervised learning")
title(s, "How do you group things nobody has labelled?", w=6.4, size=28)
dots(s, scatter, ["9FB4C8"] * NDOT)
txt(s, "illus", 6.8, 6.45, 5.6, 0.3, "Illustration · each dot = one catchment", size=10, color=DIM)
AN = [("Think of a class of students", "No one tells you who belongs together."),
      ("Each student has attributes", "height, subjects, sports, travel time…  For a catchment: its 32 features."),
      ("Group the ones that are alike", "Students with similar attributes end up together — no labels needed."),
      ("That's unsupervised learning", "HillScope never sees flood labels when it forms groups.")]
for i, (t, dsc) in enumerate(AN):
    txt(s, f"an{i}", 0.6, 1.95 + i * 1.12, 5.9, 1.05, [[(t, {"font": HEAD, "size": 17})], [(dsc, {"size": 13, "color": MUTED})]])
AUTO(n, "kicker", "fade", 0.1, 0.5)
AUTO(n, "title", "fade", 0.2, 0.6)
for i in range(NDOT):
    AUTO(n, f"!!d{i}", "zoom", 0.6 + 0.04 * i, 0.3)
for i in range(NDOT):
    d.anim(n, f"!!d{i}", "path", "with", delay=2.2 + 0.05 * i, dur=rnd.uniform(4, 7),
           path=f"M 0 0 L {rnd.uniform(-0.006, 0.006):.4f} {rnd.uniform(-0.01, 0.01):.4f} E", reverse=True, repeat=9999,
           bg=True)
for i in range(4):
    CLICK(n, f"an{i}", "wipe", 0.5, dir=4)
AFTER(n, "illus", "fade", 0.3)
nav(d, s, n)
footer(s, n, ACT[2])
d.trans(n, 3849, 1.0)
d.notes(s, """
SAY: Imagine a class of students. Nobody tells you who belongs together, but you know their attributes. You'd
naturally put similar students in the same group. That's unsupervised learning. For us, each dot is a catchment and
its attributes are its 32 features.
CLICKS: four steps of the analogy.
CLARIFY: the dots are an illustration, not project data. The key point: no flood labels are used to form groups.
NEXT: "Watch what five algorithms do with them."
""")

# 10 — five clustering algorithms
s, n = d.slide()
bg_grid(d, s, n)
kicker(s, "Act II  ·  Five clustering algorithms  —  click a method")
title(s, "Five ways to find the groups", size=30)
dots(s, clustered, [CL[m][1] for m in member])
for k, ((cx, cy), c) in enumerate(CL):
    cz = box(s, f"cen{k}", cx - 0.14, cy - 0.14, 0.28, 0.28, fill=None, line="FFFFFF", lw=2, shape=MSO_SHAPE.MATH_PLUS)
ALG = [("K-Means", "nearest centre", "Moves k centres until each point sits with its nearest one."),
       ("Ward", "hierarchical merging", "Merges groups step by step, always the pair that adds least spread."),
       ("DBSCAN", "dense regions", "Groups dense neighbourhoods; isolated points become noise."),
       ("HDBSCAN", "density hierarchy", "Like DBSCAN across many densities; can leave many points as noise."),
       ("Gaussian mixture", "overlapping ellipses", "Fits soft, elliptical groups; each point gets a probability.")]
for i, (t, sub, dsc) in enumerate(ALG):
    b = box(s, f"alg{i}", 0.6, 1.75 + i * 0.98, 5.0, 0.82, fill=PANEL, line=LINE, radius=0.2, alpha=0.92)
    label(b, [[(t, {"font": HEAD, "size": 15}), ("   " + sub, {"size": 11, "color": MUTED})]], margin=0.25)
    ib = box(s, f"alginfo{i}", 0.6, 6.7 - 0.0, 10.4, 0.0 + 0.5, fill=PANEL2, line=CYAN, radius=0.3)
    ib.top = Inches(6.35)
    label(ib, [(t + ":  ", {"font": HEAD, "color": CYAN}), (dsc, {})], size=12, margin=0.25)
    d.toggle(n, ib.name, b.name)
txt(s, "illus", 6.8, 6.45, 5.6, 0.3, "Illustration · dots move into groups; white crosses = K-Means centres", size=10,
    color=DIM)
AUTO(n, "kicker", "fade", 0.1, 0.5)
AUTO(n, "title", "fade", 0.2, 0.6)
for i in range(5):
    AUTO(n, f"alg{i}", "fly", 0.5 + 0.15 * i, 0.45, dir=4)
for k, ((cx, cy), _) in enumerate(CL):
    sx, sy = [(7.2, 2.2), (12.2, 2.6), (11.8, 6.2)][k]
    CLICK(n, f"cen{k}", "fade", 0.3) if k == 0 else WITH(n, f"cen{k}", "fade", 0.3)
for k, ((cx, cy), _) in enumerate(CL):
    sx, sy = [(7.2, 2.2), (12.2, 2.6), (11.8, 6.2)][k]
    WITH(n, f"cen{k}", "path", 2.0, delay=0.3, path=f"M {(sx - cx) / W:.4f} {(sy - cy) / H:.4f} L 0 0 E")
AFTER(n, "illus", "fade", 0.3)
nav(d, s, n)
footer(s, n, ACT[2])
d.trans(n, 3849, 1.4, morph=True)
d.notes(s, """
SAY: The same dots, now grouped — the morph shows clusters forming. HillScope runs five different algorithms because
each has a different idea of what a group is: nearest centre, hierarchical merging, dense regions, a density
hierarchy, or overlapping ellipses.
CLICK: the white crosses are K-Means centres moving to the middle of their groups.
INTERACTIVE: click any algorithm for a one-sentence explanation.
NEXT: "Five answers — so which one do we trust?"
""")

# 11 — model selection
s, n = d.slide()
bg_grid(d, s, n)
bg_glow(d, s, n, "teal", x=-2, y=3, size=7)
kicker(s, "Act II  ·  Model selection  —  click a method's bar label")
title(s, "Five answers. Which one do we trust?", size=30)
small = [(0.9 + (x - 6.8) * 0.33, 1.95 + (y - 1.9) * 0.33) for x, y in clustered]
dots(s, small, [CL[m][1] for m in member], size=0.09)
txt(s, "thumb", 0.7, 3.55, 2.2, 0.3, "K-Means, k = 3", size=10, color=MUTED)
layered_chart(d, s, n, "chart_sel", XL_CHART_TYPE.COLUMN_CLUSTERED,
              ["K-Means\nk=3", "Ward\nk=6", "DBSCAN\nk=3", "HDBSCAN\nk=2", "GMM\nk=2"],
              [("Silhouette (separation)", (0.290, 0.156, 0.203, 0.352, 0.271)),
               ("Stability (resampling)", (0.93, 0.67, 0.92, 0.74, 0.99))],
              [TEAL, "5B6B7A"], 3.2, 1.95, 6.0, 4.25, size=11, gap=55, vmax=1.12, legend_y=1.55, label_size=10)
DET = {0: "K-Means k=3: silhouette 0.290 · DB 1.34 · CH 101.3 · stability 0.93 — chosen.",
       1: "Ward k=6: silhouette 0.156 · DB 1.65 · CH 67.1 · stability 0.67 — least stable.",
       2: "DBSCAN k=3: silhouette 0.203 · DB 0.90 · stability 0.92 · 20 noise; one group holds 292 catchments.",
       3: "HDBSCAN k=2: highest silhouette 0.352, but 113 catchments (35%) left as noise; stability 0.74.",
       4: "GMM k=2: silhouette 0.271 · stability 0.99 — but only two groups, penalised as too coarse."}
for i in range(5):
    hs = box(s, f"barhot{i}", 3.6 + i * 1.1, 5.75, 1.0, 0.45, fill="FFFFFF", alpha=0.0, radius=0.3)
    ib = box(s, f"barinfo{i}", 3.2, 6.3, 6.0, 0.5, fill=PANEL2, line=CYAN, radius=0.3)
    label(ib, DET[i], size=10, margin=0.2)
    d.toggle(n, ib.name, hs.name)
RULE = [("Separation", "silhouette ↑ · Davies–Bouldin ↓ · Calinski–Harabasz ↑"),
        ("Stability", "refit on 15 random 80% subsets; agreement by adjusted Rand index"),
        ("Practicality", "penalise tiny clusters, > 15% noise, k = 2 and k > 6")]
for i, (t, dsc) in enumerate(RULE):
    b = box(s, f"rule{i}", 9.55, 1.6 + i * 1.12, 3.2, 0.98, fill=PANEL, radius=0.12)
    label(b, [[(t, {"font": HEAD, "size": 13, "color": CYAN})], [(dsc, {"size": 10, "color": MUTED})]], margin=0.18)
win = box(s, "winner", 9.55, 5.0, 3.2, 1.25, fill=TEAL_D, alpha=0.5, line=TEAL, radius=0.1)
label(win, [[("Chosen for Uttarakhand", {"size": 11, "color": TEAL})], [("K-Means, k = 3", {"font": HEAD, "size": 17})],
            [("never saw a flood record", {"size": 11, "color": MUTED})]], margin=0.2)
AUTO(n, "kicker", "fade", 0.1, 0.5)
AUTO(n, "title", "fade", 0.2, 0.6)
AUTO(n, "thumb", "fade", 1.2, 0.5)
for i in range(3):
    CLICK(n, f"rule{i}", "fly", 0.45, dir=2) if i == 0 else AFTER(n, f"rule{i}", "fly", 0.45, dir=2)
CLICK(n, "winner", "fadedzoom", 0.6)
AFTER(n, "winner", "grow", 0.4, scale=105, reverse=True)
nav(d, s, n)
footer(s, n, ACT[2])
d.trans(n, 3849, 1.2, morph=True)
d.notes(s, """
SAY: Each algorithm gives an answer, so we score them. Silhouette asks how well separated the groups are; stability
asks whether we get the same groups on resampled data. CLICK 1-2: the two series build.
CLICK 3: the rule — separation, stability, practicality. It is fixed in advance and never sees flood data.
CLICK 4: K-Means with three groups wins for Uttarakhand.
WHY NOT HDBSCAN? It has the highest silhouette, 0.352, but it leaves 35% of catchments as noise — a third of the map
unexplained. Silhouette alone isn't enough.
INTERACTIVE: click under any bar for that method's full numbers.
NEXT: "With groups in place, we can ask who doesn't fit."
""")

# 12 — anomaly detection
s, n = d.slide()
bg_glow(d, s, n, "amber", x=8.5, y=1.0, size=6, drift=(-0.04, 0.03))
bg_particles(d, s, n, count=8, area=(0.4, 1.0, 5.5, 5.5), seed=12, color=AMBER)
kicker(s, "Act II  ·  Anomaly detection")
title(s, "Who doesn't fit their group?", size=30)
pos12 = list(clustered)
pos12[OUT_IDX] = (11.95, 2.2)
cols12 = [CL[m][1] for m in member]
cols12[OUT_IDX] = RED
dots(s, pos12, cols12)
ox, oy = pos12[OUT_IDX]
ring = box(s, "ring", ox - 0.5, oy - 0.5, 1.0, 1.0, fill=None, line=RED, lw=1.5, shape=MSO_SHAPE.OVAL, line_alpha=0.8)
cut1 = line(s, "cut1", 11.55, 1.6, 11.55, 6.6, color=AMBER, w=1.25, dash="dash")
cut2 = line(s, "cut2", 6.6, 2.75, 12.9, 2.75, color=AMBER, w=1.25, dash="dash")
pv = line(s, "peerline", CL[0][0][0], CL[0][0][1], ox - 0.12, oy + 0.05, color=RED, w=1.5, arrow=True)
DT = [("Isolation Forest", "How few random cuts isolate it?", "Rare points are cut off in one or two cuts. 400 trees; flag "
       "if decision < 0.", AMBER),
      ("Local Outlier Factor", "Is it lonelier than its neighbours?", "Compares local density with 20 neighbours; flag if "
       "> 1.5× sparser.", VIOLET),
      ("Peer deviation", "How far from its own group?", "Robust distance per feature from the group median — this one "
       "explains the flag.", RED)]
for i, (t, q, dsc, c) in enumerate(DT):
    txt(s, f"dt{i}", 0.6, 1.8 + i * 1.3, 5.8, 1.2, [[(t, {"font": HEAD, "size": 17, "color": c})],
        [(q, {"size": 14})], [(dsc, {"size": 11, "color": MUTED})]])
warn = box(s, "warn", 0.6, 5.85, 5.8, 0.75, fill=CRIMSON, alpha=0.18, line=RED, line_alpha=0.6, radius=0.25)
label(warn, [("An anomaly is not a dangerous catchment. ", {"font": HEAD}), ("It is different — worth a closer look.",
             {"color": MUTED})], size=12, margin=0.25)
txt(s, "illus", 6.8, 6.45, 5.6, 0.3, "Illustration", size=10, color=DIM)
AUTO(n, "kicker", "fade", 0.1, 0.5)
AUTO(n, "title", "fade", 0.2, 0.6)
AUTO(n, f"!!d{OUT_IDX}", "grow", 1.6, 0.5, scale=140, reverse=True)
CLICK(n, "dt0", "wipe", 0.5, dir=4)
WITH(n, "cut1", "wipe", 0.5, dir=1, delay=0.3)
AFTER(n, "cut2", "wipe", 0.5, dir=4)
CLICK(n, "dt1", "wipe", 0.5, dir=4)
WITH(n, "ring", "zoom", 0.6, delay=0.3)
AFTER(n, "ring", "grow", 0.5, scale=115, reverse=True)
CLICK(n, "dt2", "wipe", 0.5, dir=4)
WITH(n, "peerline", "wipe", 0.6, dir=4, delay=0.3)
CLICK(n, "warn", "fade", 0.6)
AFTER(n, "illus", "fade", 0.3)
nav(d, s, n)
footer(s, n, ACT[2])
d.trans(n, 3849, 1.2, morph=True)
d.notes(s, """
SAY: The groups are back, and one catchment has drifted away. Three detectors, three questions.
CLICK 1 — Isolation Forest: how few random cuts isolate it? Two cuts are enough for this one.
CLICK 2 — LOF: is it much lonelier than its neighbours? The ring shows its sparse neighbourhood.
CLICK 3 — Peer deviation: how far is it from its own group's typical values? This is the one that explains the flag.
CLICK 4 — read it: an anomaly is not a dangerous catchment. It's different, and worth a closer look.
NEXT: "Let's look at a real one."
""")

# 13 — peer comparison (real)
s, n = d.slide()
bg_contours(d, s, n, img="contours_soft.png", drift=(0.02, -0.015), dur=20)
box(s, "bg_dim", 0, 0, W, H, fill=BG, alpha=0.45, shape=MSO_SHAPE.RECTANGLE)
kicker(s, "Act II  ·  Peer comparison  —  real result")
title(s, "Catchment 4120725690 against its 105 peers", size=30)
cc = next(c for c in GEO["tehri"]["catchments"] if c["id"] == EXT_ID)
pjc = Proj(bounds_of([cc["rings"]], pad=0.01), 0.6, 1.75, 2.6, 2.6)
freeform(s.shapes, "extshape", cc["rings"], pjc, fill=CRIMSON, fill_alpha=0.35, line_c=RED, lw=1.5)
txt(s, "extcap", 0.6, 4.45, 2.8, 1.1, [[("Tehri sub-basin", {"size": 11, "color": MUTED})], [("Severity: extreme", {"font": HEAD, "color": RED, "size": 13})],
    [("score 0.584 · Isolation Forest", {"size": 10, "color": MUTED})]])
keys = [c["feature"] for c in PEER["anomaly"]["contributors"]][:4]
comp = sorted([c for c in PEER["comparison"] if c["key"] in keys], key=lambda c: keys.index(c["key"]))
MEAN = {"Soil moisture (monsoon)": ("Monsoon soil moisture", "drier soils than its peers (model-derived)"),
        "Soil organic carbon": ("Soil organic carbon", "much less organic carbon in topsoil (model-derived)"),
        "Sub-daily concentration": ("Rain in short bursts", "more of its rain falls in intense bursts (ERA5)"),
        "Mean slope": ("Mean slope", "gentler than typical peers (Copernicus DEM)")}
X0, X1 = 4.0, 10.0
for i, c in enumerate(comp):
    pp = c["peer"]
    lo, hi = min(pp["p10"], c["value"]), max(pp["p90"], c["value"])
    span = hi - lo
    lo -= span * 0.1
    hi += span * 0.1
    fx = (lambda lo_, hi_: (lambda v: X0 + (v - lo_) / (hi_ - lo_) * (X1 - X0)))(lo, hi)
    y = 2.25 + i * 1.1
    nm, meaning = MEAN.get(c["label"], (c["label"], ""))
    f = (lambda v: f"{v:.2f}") if abs(c["value"]) < 5 else (lambda v: f"{v:.0f}")
    unit = c["unit"]
    txt(s, f"pl{i}", X0, y - 0.48, 6.0, 0.32, [(nm, {"font": HEAD}), (f"   {f(c['value'])} vs median {f(pp['median'])} {unit}",
        {"color": RED if c["value"] < pp["median"] else AMBER})], size=13)
    box(s, f"pb{i}", fx(pp["p10"]), y + 0.04, fx(pp["p90"]) - fx(pp["p10"]), 0.14, fill="2A3A50", radius=0.5)
    box(s, f"pi{i}", fx(pp["p25"]), y, fx(pp["p75"]) - fx(pp["p25"]), 0.22, fill="5B7290", radius=0.3)
    box(s, f"pm{i}", fx(pp["median"]) - 0.015, y - 0.07, 0.03, 0.36, fill=TEXT, shape=MSO_SHAPE.RECTANGLE)
    nmdot = "!!d%d" % OUT_IDX if i == 0 else f"pv{i}"
    box(s, nmdot, fx(c["value"]) - 0.11, y, 0.22, 0.22, fill=RED, line="FFFFFF", lw=1, shape=MSO_SHAPE.OVAL)
    txt(s, f"pmean{i}", 10.3, y - 0.2, 2.6, 0.6, meaning, size=11, color=MUTED)
    shift = (fx(c["value"]) - fx(pp["median"])) / W
    for part in ("pl", "pb", "pi", "pm"):
        CLICK(n, f"{part}{i}", "fade", 0.35) if part == "pl" else WITH(n, f"{part}{i}", "fade", 0.35)
    if i > 0:
        AFTER(n, nmdot, "fade", 0.2)
        WITH(n, nmdot, "path", 1.0, path=f"M {-shift:.4f} 0 L 0 0 E")
    AFTER(n, f"pmean{i}", "fade", 0.4)
txt(s, "leg", 4.0, 6.5, 8.6, 0.3, "bar = peers 10–90%  ·  darker = 25–75%  ·  tick = peer median  ·  red = this catchment",
    size=10, color=DIM)
AUTO(n, "kicker", "fade", 0.1, 0.5)
AUTO(n, "title", "fade", 0.2, 0.6)
AUTO(n, "extshape", "fadedzoom", 0.6, 0.8)
AUTO(n, "extcap", "fade", 1.2, 0.5)
AUTO(n, "leg", "fade", 1.5, 0.5)
nav(d, s, n)
footer(s, n, ACT[2])
d.trans(n, 3849, 1.2, morph=True)
d.notes(s, """
SAY: The red dot from the last slide lands on a real result: catchment 4120725690 in the Tehri sub-basin, compared
with its 105 behavioural peers.
CLICKS: Monsoon soil moisture 0.22 against a peer median of 0.39 — much drier. Soil organic carbon 51 versus 91 g/kg.
More of its rain falls in short bursts — 0.29 versus 0.21. And it's gentler — 23 degrees versus 31.
CLARIFY: two of these drivers are model-derived and one comes from coarse reanalysis. A flag means "check this",
not "this will flood".
NEXT: "Now let's see how a user gets here in the application."
""")

# ====================================================================== 14 APPLICATION OVERVIEW (genuine screenshot)
s, n = d.slide()
bg_glow(d, s, n, "teal", x=-2.5, y=-2.5, size=7)
kicker(s, "Act III  ·  The application  —  click the chooser to start")
title(s, "A map-first geospatial workspace", size=30)
sc = 9.4 / 2400
shot = pic(s, "shot", A / "05_results.jpg", 0.6, 1.5, w=9.4, rounded=True, border=LINE)
hot_loc = box(s, "hot_loc", 0.6 + 260 * sc, 1.5 + 8 * sc, 450 * sc, 52 * sc, fill="FFFFFF", alpha=0.0, line=CYAN,
              lw=1.5, radius=0.3)
d.link(n, hot_loc.name, 15)
CAL = [("Location list & period", "pick a district, sub-basin or town"), ("Run detection", "one button starts the real pipeline"),
       ("Flags on real polygons", "HydroBASINS catchments coloured by severity"), ("Results panel", "analysed · anomalous · extreme, ranked"),
       ("Analysis · Validate · Reports", "tabs for groups, evidence and PDFs")]
for i, (t, dsc) in enumerate(CAL):
    txt(s, f"cal{i}", 10.3, 1.55 + i * 0.95, 2.7, 0.9, [[(f"{i + 1}  ", {"font": NUM, "color": AMBER}), (t, {"font": HEAD, "size": 13})],
        [(dsc, {"size": 11, "color": MUTED})]])
MK = [(470, 34), (1160, 34), (1300, 330), (2160, 330), (2050, 34)]
for i, (px, py) in enumerate(MK):
    m = box(s, f"mk{i}", 0.6 + px * sc - 0.17, 1.5 + py * sc - 0.17, 0.34, 0.34, fill=AMBER, line="FFFFFF", lw=1,
            shape=MSO_SHAPE.OVAL)
    label(m, str(i + 1), size=11, font=HEAD, color="111111", align=PP_ALIGN.CENTER, margin=0)
start = box(s, "start_demo", 10.3, 6.35, 2.45, 0.5, fill=TEAL_D, line=TEAL, radius=0.5)
label(start, "Start the demo  ›", size=13, font=HEAD, align=PP_ALIGN.CENTER, margin=0.05)
d.link(n, "start_demo", 15)
txt(s, "cap", 0.6, 6.85, 9.4, 0.3, "Genuine screenshot · run 8a5abdab583b · Imagery © Esri, Maxar, Earthstar Geographics",
    size=9, color=DIM)
AUTO(n, "kicker", "fade", 0.1, 0.5)
AUTO(n, "title", "fade", 0.2, 0.6)
AUTO(n, "shot", "fadedzoom", 0.5, 1.0)
AUTO(n, "shot", "grow", 1.6, 14, scale=103, reverse=True, repeat=9999, bg=True)
AUTO(n, "cap", "fade", 1.6, 0.5)
for i in range(5):
    CLICK(n, f"mk{i}", "zoom", 0.3)
    WITH(n, f"cal{i}", "fade", 0.4)
    AFTER(n, f"mk{i}", "grow", 0.3, scale=135, reverse=True)
CLICK(n, "start_demo", "zoom", 0.4)
AFTER(n, "hot_loc", "fade", 0.4)
nav(d, s, n)
footer(s, n, ACT[3])
d.trans(n, 3849, 1.0)
d.notes(s, """
SAY: This is the real HillScope AI interface — a screenshot taken after an actual run. One map, a location list,
a single Run button, results on real catchment polygons, and tabs for analysis, validation and reports.
CLICKS: five numbered callouts, then the demo button.
INTERACTIVE: click the highlighted location chooser or "Start the demo" to walk through a run.
CLARIFY: the next slides are a click-through of genuine screenshots and data — the slides don't operate the live app.
NEXT: "First, choose where to look."
""")

# ====================================================================== 15 SELECTING A STUDY AREA (UK map)
s, n = d.slide()
bg_grid(d, s, n)
kicker(s, "Act III  ·  Step 1  —  choose an area  ·  click Tehri to continue")
title(s, "Four ways to choose where to look", size=30)
pj = Proj(UKB, 0.5, 1.4, 7.6, 5.4)
ukg = catchments_group(s, "!!ukc", pj, regions=("uttarakhand",), fill="1F6FB0", line_c="9FD8E8", lw=0.3,
                       line_alpha=0.45, fill_alpha=0.22)
freeform(s.shapes, "!!ukst", GEO["states"]["uttarakhand"], pj, line_c=TEXT, lw=1.6)
th = freeform(s.shapes, "!!tehri", GEO["tehri"]["outline"], pj, fill=LIME, fill_alpha=0.12, line_c=LIME, lw=2.2)
d.link(n, "!!tehri", 16)
tx, ty = pj(78.25, 31.2)
txt(s, "tehri_lbl", tx - 1.7, ty - 0.1, 1.7, 0.6, [[("Tehri", {"font": HEAD, "color": LIME, "size": 13})],
    [("4524680 · 7,367 km²", {"size": 9, "color": MUTED})]], align=PP_ALIGN.RIGHT)
rect = box(s, "demo_rect", 3.6, 3.3, 1.8, 1.3, fill=CYAN, alpha=0.08, line=CYAN, lw=1.5, radius=0.01,
           shape=MSO_SHAPE.RECTANGLE)
rect.line.dash_style = 4
poly = freeform(s.shapes, "demo_poly", [[[79.6, 30.2], [80.2, 30.05], [80.45, 29.6], [79.85, 29.35], [79.45, 29.75], [79.6, 30.2]]],
                pj, fill=AMBER, fill_alpha=0.08, line_c=AMBER, lw=1.5)
one = next(c for c in GEO["catchments"]["uttarakhand"] if c["id"] == "4120749670") if any(
    c["id"] == "4120749670" for c in GEO["catchments"]["uttarakhand"]) else GEO["catchments"]["uttarakhand"][40]
freeform(s.shapes, "demo_one", one["rings"], pj, fill=VIOLET, fill_alpha=0.6, line_c="FFFFFF", lw=1.2)
TOOLS = [("Draw rectangle", "drag a box over a valley", CYAN), ("Draw polygon", "click points, double-click to finish", AMBER),
         ("Select catchment", "one HydroBASINS catchment", VIOLET), ("Pick from list", "46 sub-basins · 25 districts · 115 towns", LIME)]
for i, (t, dsc, c) in enumerate(TOOLS):
    b = box(s, f"tool{i}", 8.55, 1.55 + i * 0.86, 4.2, 0.74, fill=PANEL, line=c, lw=1, radius=0.25, alpha=0.92)
    label(b, [[(t, {"font": HEAD, "size": 14, "color": c})], [(dsc, {"size": 10, "color": MUTED})]], margin=0.22)
pic(s, "menu", A / "menu_locations.png", 8.55, 5.05, w=4.2, h=1.75, crop=fit_crop(A / "menu_locations.png", 4.2, 1.75, "top"),
    rounded=True, border=LINE)
txt(s, "menucap", 8.55, 6.82, 4.2, 0.2, "genuine location list", size=9, color=DIM)
AUTO(n, "kicker", "fade", 0.1, 0.5)
AUTO(n, "title", "fade", 0.2, 0.6)
AUTO(n, "!!ukc", "fade", 0.4, 1.0)
AUTO(n, "!!ukst", "fade", 0.4, 1.0)
CLICK(n, "tool0", "fly", 0.4, dir=2)
WITH(n, "demo_rect", "wipe", 0.8, dir=8, delay=0.2)
AFTER(n, "demo_rect", "fade", 0.4, exit=True, delay=0.6)
CLICK(n, "tool1", "fly", 0.4, dir=2)
WITH(n, "demo_poly", "wipe", 1.0, dir=4, delay=0.2)
AFTER(n, "demo_poly", "fade", 0.4, exit=True, delay=0.6)
CLICK(n, "tool2", "fly", 0.4, dir=2)
WITH(n, "demo_one", "zoom", 0.5, delay=0.2)
AFTER(n, "demo_one", "grow", 0.4, scale=130, reverse=True)
AFTER(n, "demo_one", "fade", 0.4, exit=True, delay=0.3)
CLICK(n, "tool3", "fly", 0.4, dir=2)
WITH(n, "menu", "fade", 0.5, delay=0.2)
WITH(n, "menucap", "fade", 0.5, delay=0.2)
AFTER(n, "!!tehri", "fade", 0.6)
WITH(n, "tehri_lbl", "fade", 0.6)
AFTER(n, "!!tehri", "grow", 0.5, scale=106, reverse=True)
nav(d, s, n)
footer(s, n, ACT[3])
d.trans(n, 3930, 1.0)
d.notes(s, """
SAY: Uttarakhand's 322 hill catchments. There are four ways to choose an area.
CLICK 1 rectangle, CLICK 2 polygon, CLICK 3 a single catchment, CLICK 4 the location list — here we pick the Tehri
sub-basin: 7,367 square kilometres.
INTERACTIVE: click the green Tehri outline to run the investigation.
CLARIFY: whatever you choose, the model is fitted on the whole state so the comparisons stay regional.
NEXT: "Press Run."
""")

# ====================================================================== 16 RUNNING THE INVESTIGATION
s, n = d.slide()
bg_grid(d, s, n)
bg_scan(d, s, n, dur=7)
kicker(s, "Act III  ·  Step 2  —  run the investigation  ·  click RUN")
title(s, "One button. Real stages, reported live.", size=30)
pjs = Proj(TEHRI_B, 10.65, 0.35, 2.2, 1.6)
freeform(s.shapes, "!!tehri", GEO["tehri"]["outline"], pjs, fill=LIME, fill_alpha=0.12, line_c=LIME, lw=1.6)
txt(s, "sel", 10.4, 1.95, 2.7, 0.3, "Tehri · 48 catchments", size=10, color=LIME, align=PP_ALIGN.CENTER)
run = box(s, "runbtn", 0.6, 1.75, 2.6, 0.62, fill=TEAL, radius=0.25)
label(run, "▶  RUN DETECTION", size=14, font=HEAD, color="05201C", align=PP_ALIGN.CENTER)
STAGES = [("Acquiring datasets", "CHIRPS daily rainfall: 20/20 years ready"),
          ("Preparing catchments", "322 hill catchments retained of 386"),
          ("Extracting features", "32 features after redundancy pruning (36 computed)"),
          ("Running clustering", "sweeping hyperparameters for all five algorithms"),
          ("Evaluating cluster quality", "silhouette · Davies–Bouldin · stability"),
          ("Detecting anomalous catchments", "Isolation Forest · LOF · peer deviation"),
          ("Generating behavioural profiles", "plain-language group descriptions")]
track = box(s, "track", 0.6, 2.65, 6.4, 0.08, fill=LINE, radius=0.5, shape=MSO_SHAPE.RECTANGLE)
fillb = box(s, "progress", 0.6, 2.65, 6.4, 0.08, fill=TEAL, radius=0.5, shape=MSO_SHAPE.RECTANGLE)
for i, (t, dsc) in enumerate(STAGES):
    y = 2.88 + i * 0.44
    ck = txt(s, f"ck{i}", 0.6, y, 0.4, 0.4, "✓", size=15, color=TEAL, font=HEAD)
    txt(s, f"sg{i}", 1.0, y, 6.0, 0.5, [(t, {"font": HEAD, "size": 13}), ("   " + dsc, {"size": 10, "color": MUTED})])
pic(s, "log", A / "running_log.png", 7.5, 2.65, w=3.2, rounded=True, border=LINE)
txt(s, "logcap", 7.5, 5.5, 3.2, 0.3, "genuine run log from the application", size=9, color=DIM)
ARCH = [("Browser", "React + MapLibre map"), ("FastAPI", "REST API, layers, reports"), ("Job executor", "background run, stage log"),
        ("ML pipeline", "features → clusters → anomalies"), ("Storage", "SQLite · run JSON · models")]
for i, (t, dsc) in enumerate(ARCH):
    x = 0.6 + i * 2.45
    b = box(s, f"arch{i}", x, 6.35, 2.2, 0.48, fill=PANEL, line=LINE, radius=0.3)
    label(b, t, size=11, font=HEAD, align=PP_ALIGN.CENTER, margin=0.05)
    ib = box(s, f"archinfo{i}", 10.85, 2.75 + i * 0.56, 2.0, 0.48, fill=PANEL2, line=CYAN, radius=0.3)
    label(ib, [[(t, {"font": HEAD, "size": 9, "color": CYAN})], [(dsc, {"size": 9})]], align=PP_ALIGN.CENTER, margin=0.04)
    d.toggle(n, ib.name, b.name)
    if i < 4:
        line(s, f"aa{i}", x + 2.2, 6.59, x + 2.45, 6.59, color=CYAN, w=1.25, arrow=True)
txt(s, "archcap", 10.85, 2.3, 2.0, 0.4, "click an architecture box ↓", size=10, color=MUTED, align=PP_ALIGN.CENTER)
nxt = box(s, "to_results", 10.9, 5.75, 1.85, 0.5, fill=TEAL_D, line=TEAL, radius=0.5)
label(nxt, "View results  ›", size=12, font=HEAD, align=PP_ALIGN.CENTER, margin=0.05)
d.link(n, "to_results", 17)
AUTO(n, "kicker", "fade", 0.1, 0.5)
AUTO(n, "title", "fade", 0.2, 0.6)
AUTO(n, "sel", "fade", 1.0, 0.5)
AUTO(n, "track", "fade", 0.6, 0.4)
for i in range(5):
    AUTO(n, f"arch{i}", "rise", 0.8 + 0.12 * i, 0.4)
    if i < 4:
        AUTO(n, f"aa{i}", "wipe", 1.0 + 0.12 * i, 0.3, dir=4)
AUTO(n, "archcap", "fade", 1.6, 0.5)
d.spec["interactive"].append({"slide": n, "shape": "progress", "trigger": "runbtn", "fx": "wipe", "dir": 4, "dur": 7.0})
for i in range(7):
    d.spec["interactive"].append({"slide": n, "shape": f"sg{i}", "trigger": "runbtn", "fx": "fade", "delay": i * 1.0, "dur": 0.4, "with": True})
    d.spec["interactive"].append({"slide": n, "shape": f"ck{i}", "trigger": "runbtn", "fx": "zoom", "delay": i * 1.0 + 0.7, "dur": 0.3, "with": True})
d.spec["interactive"].append({"slide": n, "shape": "log", "trigger": "runbtn", "fx": "fade", "delay": 0.5, "dur": 0.8, "with": True})
d.spec["interactive"].append({"slide": n, "shape": "logcap", "trigger": "runbtn", "fx": "fade", "delay": 0.5, "dur": 0.8, "with": True})
d.spec["interactive"].append({"slide": n, "shape": "to_results", "trigger": "runbtn", "fx": "zoom", "delay": 7.3, "dur": 0.4, "with": True})
nav(d, s, n)
footer(s, n, ACT[3])
d.trans(n, 3849, 1.1, morph=True)
d.notes(s, """
SAY: Pressing Run starts a real background job. The stage names here are the application's own, and the messages
come from the live run on Tehri: CHIRPS 20 of 20 years ready, 322 hill catchments retained of 386, 32 features
after pruning, then clustering, quality checks, anomaly detection and behavioural profiles. On a laptop the run took
about 32 seconds.
INTERACTIVE: click RUN DETECTION to play the stages; then "View results". Click any architecture box for its role.
CLARIFY: validation against flood history and the PDF report are produced from the stored run results.
NEXT: "Here's what came back."
""")

# ====================================================================== 17 REAL TEHRI DEMONSTRATION (big native map)
s, n = d.slide()
bg_contours(d, s, n, img="contours_soft.png", drift=(0.015, 0.01), dur=24)
kicker(s, "Act III  ·  Step 3  —  real result  ·  click the red catchment")
title(s, "Tehri sub-basin, 2001–2020", size=30)
pjt, tg = tehri_map(s, TEHRI_B, 0.45, 1.35, 7.6, 5.55)
ext = next(c for c in GEO["tehri"]["catchments"] if c["id"] == EXT_ID)
hotx = freeform(s.shapes, "hot_extreme", ext["rings"], pjt, fill="FFFFFF", fill_alpha=0.0, line_c=None)
d.link(n, "hot_extreme", 18)
ecx, ecy = pjt(*centroid(ext["rings"]))
ring = box(s, "pulse_ring", ecx - 0.35, ecy - 0.35, 0.7, 0.7, fill=None, line=RED, lw=2, shape=MSO_SHAPE.OVAL)
STATS = [("Sub-basin", "4524680", TEXT), ("Area", "7,367 km²", TEXT), ("Period", "2001–2020", TEXT),
         ("Analysed", "48", TEXT), ("Flagged", "8", AMBER)]
for i, (k, v, c) in enumerate(STATS):
    txt(s, f"kv{i}", 8.5 + (i % 2) * 2.2, 1.5 + (i // 2) * 0.82, 2.1, 0.8, [[(k.upper(), {"size": 9, "color": MUTED, "char": 2})],
        [(v, {"font": NUM, "size": 22, "color": c})]])
SV = [("4", "unusual", AMBER), ("3", "high", RED), ("1", "extreme", CRIMSON)]
for i, (k, v, c) in enumerate(SV):
    b = box(s, f"sv{i}", 8.5 + i * 1.45, 4.05, 1.35, 1.0, fill=c, alpha=0.22, line=c, radius=0.1)
    label(b, [[(k, {"font": NUM, "size": 26})], [(v, {"size": 11})]], align=PP_ALIGN.CENTER, margin=0.05)
abtn = box(s, "btn_analysis", 8.5, 5.3, 2.0, 0.48, fill=PANEL2, line=CYAN, radius=0.5)
label(abtn, "Analysis tab", size=12, font=HEAD, align=PP_ALIGN.CENTER, margin=0.05)
ap = pic(s, "analysis_panel", A / "panel_analysis.png", 8.5, 1.4, h=5.4, rounded=True, border=CYAN)
d.toggle(n, "analysis_panel", "btn_analysis")
go = box(s, "to_investigate", 10.7, 5.3, 2.05, 0.48, fill=TEAL_D, line=TEAL, radius=0.5)
label(go, "Investigate  ›", size=12, font=HEAD, align=PP_ALIGN.CENTER, margin=0.05)
d.link(n, "to_investigate", 18)
txt(s, "maplegend", 8.5, 6.5, 4.3, 0.45, "Real HydroBASINS polygons on Copernicus GLO-90 terrain · HydroRIVERS (Strahler ≥ 5) · "
    "dark red = extreme, red = high, amber = unusual", size=9, color=DIM)
txt(s, "nf", 8.5, 5.88, 4.3, 0.5, "Not flood probability. Colours show how unusual a catchment's measured profile is.",
    size=10, color=MUTED)
AUTO(n, "kicker", "fade", 0.1, 0.5)
AUTO(n, "title", "fade", 0.2, 0.6)
AUTO(n, "!!tehri_rv", "wipe", 0.9, 1.4, dir=1)
AUTO(n, "maplegend", "fade", 1.6, 0.5)
for i in range(5):
    CLICK(n, f"kv{i}", "fade", 0.35) if i == 0 else WITH(n, f"kv{i}", "fade", 0.35, delay=0.12 * i)
CLICK(n, "sv0", "zoom", 0.4)
AFTER(n, "sv1", "zoom", 0.4)
AFTER(n, "sv2", "zoom", 0.4)
CLICK(n, "pulse_ring", "zoom", 0.4)
AFTER(n, "pulse_ring", "grow", 0.8, scale=125, reverse=True, repeat=9999)
WITH(n, "nf", "fade", 0.5, delay=0.2)
WITH(n, "btn_analysis", "fade", 0.4, delay=0.4)
WITH(n, "to_investigate", "fade", 0.4, delay=0.5)
nav(d, s, n)
footer(s, n, ACT[3])
d.trans(n, 3849, 1.4, morph=True)
d.notes(s, """
SAY: The selected area grows into the real result. Sub-basin 4524680, Tehri: 7,367 square kilometres, 2001 to 2020,
48 catchments analysed, 8 flagged — 4 unusual, 3 high, 1 extreme. Every polygon is a real HydroBASINS catchment on
real terrain, with the main rivers.
CLICKS: the numbers, the severity counts, then the pulsing ring marks the extreme catchment.
INTERACTIVE: "Analysis tab" shows the genuine clustering panel (3 groups, silhouette 0.29); click it to close.
Click the red catchment or "Investigate" to zoom in.
CLARIFY: colours are unusualness, not flood probability.
NEXT: "Let's zoom into the extreme one."
""")

# ====================================================================== 18 UNDERSTANDING THE RESULTS (morph zoom)
s, n = d.slide()
cx, cy = centroid(ext["rings"])
span_lat = (TEHRI_B[3] - TEHRI_B[1]) / 2.6
k = math.cos(math.radians(cy))
zb = (cx - span_lat * 7.6 / 5.55 / k / 2 * 1.0 - 0.06, cy - span_lat / 2, cx + span_lat * 7.6 / 5.55 / k / 2 - 0.06, cy + span_lat / 2)
pjz, _ = tehri_map(s, zb, 0.0, 0.0, 8.0, 7.5)
box(s, "fade_r", 7.6, 0, 5.8, H, fill=BG, alpha=0.92, shape=MSO_SHAPE.RECTANGLE)
kicker(s, "Act III  ·  Step 4  —  understand the flag", x=8.0)
title(s, "Why it stands out", x=8.0, w=5, size=28)
inv = pic(s, "inv_panel", A / "panel_investigation.png", 8.0, 1.5, h=4.1, rounded=True, border=LINE)
inv_crop = None
WHY = [("Unusual", "drier soils, less organic carbon, more bursty rain and gentler slopes than its 105 peers", AMBER),
       ("Not dangerous by itself", "the flag does not predict a flood or estimate a probability", RED),
       ("What to do", "check in the field or with finer data before acting", TEAL)]
for i, (t, dsc, c) in enumerate(WHY):
    txt(s, f"why{i}", 10.75, 1.55 + i * 1.35, 2.3, 1.3, [[(t, {"font": HEAD, "size": 14, "color": c})], [(dsc, {"size": 11, "color": MUTED})]])
pbtn = box(s, "btn_peer", 8.0, 5.85, 2.4, 0.48, fill=PANEL2, line=CYAN, radius=0.5)
label(pbtn, "Peer deviations", size=12, font=HEAD, align=PP_ALIGN.CENTER, margin=0.05)
pp = pic(s, "peer_png", A / "paper_fig8_peer.png", 8.0, 1.5, w=5.0, border=CYAN)
d.toggle(n, "peer_png", "btn_peer")
rb = box(s, "to_report", 10.6, 5.85, 2.3, 0.48, fill=TEAL_D, line=TEAL, radius=0.5)
label(rb, "Assessment report  ›", size=12, font=HEAD, align=PP_ALIGN.CENTER, margin=0.05)
d.link(n, "to_report", 19)
ecx, ecy = pjz(cx, cy)
tag = box(s, "ext_tag", min(ecx + 0.6, 5.6), ecy - 1.4, 2.0, 0.62, fill=CRIMSON, alpha=0.85, radius=0.3)
label(tag, [[("4120725690", {"font": MONO, "size": 11})], [("extreme · score 0.584", {"size": 10})]], margin=0.15)
AUTO(n, "kicker", "fade", 0.3, 0.5)
AUTO(n, "title", "fade", 0.4, 0.6)
AUTO(n, "ext_tag", "zoom", 1.0, 0.5)
AUTO(n, "inv_panel", "fly", 1.2, 0.7, dir=2)
for i in range(3):
    CLICK(n, f"why{i}", "wipe", 0.5, dir=4)
AFTER(n, "btn_peer", "fade", 0.4)
WITH(n, "to_report", "fade", 0.4, delay=0.15)
nav(d, s, n)
footer(s, n, ACT[3])
d.trans(n, 3849, 1.5, morph=True)
d.notes(s, """
SAY: The map zooms into the extreme catchment. The application's investigation panel — genuine screenshot — lists
its location, behaviour group, the detectors that flagged it, and the strongest peer deviations.
CLICKS: Unusual — drier, less organic carbon, burstier rain, gentler slopes. Not dangerous by itself — no flood
prediction. What to do — check it with finer data or in the field.
INTERACTIVE: "Peer deviations" opens the peer comparison chart; "Assessment report" moves on.
NEXT: "All of this ends up in a report."
""")

# ====================================================================== 19 ASSESSMENT REPORT (real pages)
s, n = d.slide()
bg_glow(d, s, n, "blue", x=6.5, y=-2.5, size=8)
bg_particles(d, s, n, count=10, seed=19)
kicker(s, "Act III  ·  Step 5  —  the assessment report  ·  click a page to enlarge")
title(s, "Five A4 pages, generated from the run", size=30)
PAGES = [("Results", "executive summary, map, counts"), ("Peer comparisons", "anomaly table, explanations, peer chart"),
         ("Environment", "rainfall, terrain, built-up land, data-quality check"), ("Evidence", "historical records with uncertainty"),
         ("Provenance & limits", "methods, limitations, citations, licences")]
for i, (t, dsc) in enumerate(PAGES):
    x = 0.6 + i * 2.5
    p = pic(s, f"pg{i}", G / f"report_p{i + 1}.png", x, 1.65, w=2.25, border=LINE)
    txt(s, f"pgt{i}", x, 4.95, 2.3, 0.9, [[(f"{i + 1}  ", {"font": NUM, "color": CYAN}), (t, {"font": HEAD, "size": 13})],
        [(dsc, {"size": 10, "color": MUTED})]])
    big = pic(s, f"pgbig{i}", G / f"report_p{i + 1}.png", 3.6, 0.3, h=6.9, border=CYAN, lw=1.5)
    d.toggle(n, big.name, p.name, fx="fadedzoom")
note = box(s, "repnote", 0.6, 6.05, 12.1, 0.6, fill=PANEL, radius=0.3)
label(note, [("Every report states: ", {"font": HEAD, "color": CYAN}), ("model fitted on all 322 Uttarakhand catchments · "
              "anomaly ≠ flood probability · data sources and licences · CHIRPS homogeneity check", {"color": MUTED})],
      size=11, margin=0.3)
AUTO(n, "kicker", "fade", 0.1, 0.5)
AUTO(n, "title", "fade", 0.2, 0.6)
for i in range(5):
    AUTO(n, f"pg{i}", "fly", 0.6 + 0.25 * i, 0.6, dir=11)
for i in range(5):
    CLICK(n, f"pgt{i}", "fade", 0.4)
    WITH(n, f"pg{i}", "grow", 0.4, scale=106, reverse=True)
CLICK(n, "repnote", "wipe", 0.6, dir=4)
nav(d, s, n)
footer(s, n, ACT[3])
d.trans(n, 3895, 1.0)
d.notes(s, """
SAY: Any area can be turned into a five-page A4 assessment. These are the real pages generated for the Tehri run:
results and the map; anomaly findings with explanations and the peer chart; the environment including a rainfall
data-quality check; historical flood evidence with its uncertainty; and methods, limitations and licences.
CLICKS: each page's role, then what every report states.
INTERACTIVE: click any page to enlarge it; click the large page to close.
NEXT: "So does any of this hold up against real floods? Act four."
""")

# ====================================================================== 20 CLUSTERING EVALUATION
s, n = d.slide()
bg_grid(d, s, n)
bg_glow(d, s, n, "amber", x=9, y=-2, size=6.5)
kicker(s, "Act IV  ·  Clustering evaluation")
title(s, "Do the groups know something elevation doesn't?", size=30)
layered_chart(d, s, n, "chart_val", XL_CHART_TYPE.COLUMN_CLUSTERED,
              ["UK · Full", "UK · Rain+terrain", "UK · Rain response", "HP · Full", "HP · Rain+terrain", "HP · Rain response"],
              [("Discovered groups", (0.122, 0.182, 0.250, 0.000, 0.092, 0.089)),
               ("Elevation bands (same number of groups)", (0.145, 0.145, 0.182, 0.318, 0.312, 0.312))],
              [AMBER, "5B6B7A"], 0.6, 1.95, 7.6, 4.3, size=11, gap=70, vmax=0.36, legend_y=1.55, label_size=10)
txt(s, "valcap", 0.6, 6.3, 7.6, 0.55, "ε² = how strongly flood counts differ between groups, 2021–2023 (years the model never "
    "saw). UK = Uttarakhand, 36 events · HP = Himachal Pradesh, 101 events.", size=10, color=MUTED)
win = box(s, "win", 8.55, 1.6, 4.2, 2.15, fill=TEAL_D, alpha=0.45, line=TEAL, radius=0.08)
label(win, [[("Uttarakhand", {"size": 11, "color": TEAL})], [("0.25", {"font": NUM, "size": 44, "color": AMBER}),
            ("  vs  ", {"size": 15, "color": MUTED}), ("0.18", {"font": NUM, "size": 28, "color": "9AA5B1"})],
            [("rain-response groups beat same-size elevation bands", {"size": 12})]], margin=0.25)
hp = box(s, "hp", 8.55, 3.9, 4.2, 1.45, fill=PANEL, line=RED, radius=0.08)
label(hp, [[("Himachal Pradesh", {"size": 11, "color": RED})], [("Elevation bands performed better in every reported "
            "comparison.", {"size": 12})]], margin=0.25)
lesson = box(s, "lesson", 8.55, 5.5, 4.2, 1.1, fill=PANEL2, radius=0.08)
label(lesson, [[("Lesson", {"font": HEAD, "color": CYAN, "size": 12})], [("Best internal score (HDBSCAN, silhouette 0.455) "
                "carried almost no flood signal. Quality ≠ relevance.", {"size": 11, "color": MUTED})]], margin=0.25)
for nm, info in (("win", "Uttarakhand rain-response: K-Means k=4, 15 features, silhouette 0.250, stability 0.95; "
                  "ε² 0.157 concurrent (2001–20) and 0.250 out-of-period; Kruskal–Wallis p ≈ 9 × 10⁻¹⁸."),
                 ("hp", "Himachal: 149 concurrent and 101 out-of-period events; bands 0.31–0.40 vs groups 0.00–0.32.")):
    ib = box(s, f"{nm}_info", 0.6, 6.25, 7.6, 0.6, fill=PANEL2, line=CYAN, radius=0.3)
    label(ib, info, size=10, margin=0.2)
    d.toggle(n, ib.name, nm)
AUTO(n, "kicker", "fade", 0.1, 0.5)
AUTO(n, "title", "fade", 0.2, 0.6)
AUTO(n, "valcap", "fade", 0.8, 0.5)
CLICK(n, "win", "fadedzoom", 0.6)
AFTER(n, "win", "grow", 0.4, scale=104, reverse=True)
CLICK(n, "hp", "fly", 0.5, dir=2)
CLICK(n, "lesson", "fade", 0.6)
nav(d, s, n)
footer(s, n, ACT[4])
d.trans(n, 1793, 1.0)
d.notes(s, """
SAY: The key test. For each grouping, how strongly do flood counts in 2021–2023 — years the features never saw —
differ between groups? We compare with elevation bands of the same size.
CLICKS: groups first, then the elevation baseline. In Uttarakhand, rain-response groups reach 0.25 against 0.18 —
they carry information beyond elevation. In Himachal Pradesh, elevation bands win every comparison.
LESSON: the clustering with the best internal score carried almost no flood signal. Internal quality isn't
real-world relevance — which is why the baseline is always shown.
INTERACTIVE: click the Uttarakhand or Himachal cards for the details.
NEXT: "What about the anomaly flags?"
""")

# ====================================================================== 21 ANOMALY EVALUATION
s, n = d.slide()
bg_glow(d, s, n, "teal", x=-2.5, y=2.5, size=7)
bg_particles(d, s, n, count=10, seed=21, color=AMBER)
kicker(s, "Act IV  ·  Anomaly evaluation")
title(s, "Are flagged catchments flooded more often?", size=30)
for i, (reg, f, tot, c) in enumerate((("Uttarakhand", 44, 322, AMBER), ("Himachal Pradesh", 51, 386, RED))):
    y = 1.85 + i * 1.45
    txt(s, f"rg{i}", 0.6, y, 3, 0.4, reg, size=14, font=HEAD)
    txt(s, f"num{i}", 0.6, y + 0.35, 3, 0.9, [(f"{f}", {"font": NUM, "size": 40, "color": c}), (f" / {tot} flagged", {"size": 16, "color": MUTED})])
    box(s, f"bar_bg{i}", 3.9, y + 0.55, 4.0, 0.3, fill=PANEL2, radius=0.5)
    box(s, f"bar{i}", 3.9, y + 0.55, 4.0 * f / tot, 0.3, fill=c, radius=0.5)
    txt(s, f"pct{i}", 3.9 + 4.0 * f / tot + 0.15, y + 0.47, 1.2, 0.4, f"{100 * f / tot:.1f}%", size=13, color=c, font=NUM)
rr = box(s, "rr", 8.4, 1.75, 4.35, 2.55, fill=PANEL, line=AMBER, radius=0.08)
label(rr, [[("Uttarakhand, 2001–2020", {"size": 11, "color": MUTED})], [("1.15×", {"font": NUM, "size": 46, "color": AMBER})],
           [("flood records per catchment-year for flagged vs normal catchments  ·  p = 0.026", {"size": 12})]], margin=0.3)
cav = box(s, "caveat", 0.6, 4.95, 12.15, 1.55, fill=CRIMSON, alpha=0.16, line=RED, line_alpha=0.6, radius=0.08)
label(cav, [[("Small and inconsistent", {"font": HEAD, "size": 16, "color": TEXT})],
            [("Within elevation bands the flash-flood ratio falls below 1 (0.92); in Himachal Pradesh all-event ratios are "
              "about 0.96–1.13. The flags are for investigation — they are not risk indicators.", {"size": 13, "color": MUTED})]],
      margin=0.35)
AUTO(n, "kicker", "fade", 0.1, 0.5)
AUTO(n, "title", "fade", 0.2, 0.6)
for i in range(2):
    CLICK(n, f"rg{i}", "fade", 0.4) if i == 0 else AFTER(n, f"rg{i}", "fade", 0.4)
    WITH(n, f"num{i}", "fade", 0.5)
    WITH(n, f"bar_bg{i}", "fade", 0.4)
    AFTER(n, f"bar{i}", "wipe", 0.8, dir=4)
    AFTER(n, f"pct{i}", "fade", 0.3)
CLICK(n, "rr", "fadedzoom", 0.6)
AFTER(n, "rr", "grow", 0.4, scale=104, reverse=True)
CLICK(n, "caveat", "wipe", 0.7, dir=4)
nav(d, s, n)
footer(s, n, ACT[4])
d.trans(n, 3853, 0.9)
d.notes(s, """
SAY: Isolation Forest flagged 44 of 322 catchments in Uttarakhand and 51 of 386 in Himachal — about 13–14% in each.
CLICK: In Uttarakhand, flagged catchments have 1.15 times as many flood records per catchment-year, p = 0.026.
CLICK: But it's small and inconsistent. Within elevation bands, the flash-flood ratio drops below one, and in Himachal
the ratios hover around one. So the flags tell you where to look — they are not risk indicators.
NEXT: "And while building all this, we found a problem in the rainfall data."
""")

# ====================================================================== 22 CHIRPS DISCOVERY (native bar chart)
s, n = d.slide()
bg_grid(d, s, n)
bg_scan(d, s, n, dur=9)
kicker(s, "Act IV  ·  A data-quality discovery")
title(s, "The rainfall record jumps in 2010", size=30)
YRS = list(range(2001, 2021))
RAIN = [651.9, 753.9, 788.8, 760.1, 796.5, 778.0, 888.9, 806.6, 1210.3, 1452.9, 1808.8, 1463.2, 1803.2, 1256.4,
        1421.4, 1257.2, 1500.4, 1573.0, 1424.9, 1297.7]
X0, Y0, CW_, CH_ = 1.3, 6.1, 7.3, 4.0
VMAX = 2000
bw = CW_ / 20
for v in (0, 500, 1000, 1500, 2000):
    yy = Y0 - v / VMAX * CH_
    line(s, f"gl{v}", X0, yy, X0 + CW_, yy, color="1A273A", w=0.75)
    txt(s, f"gt{v}", 0.55, yy - 0.15, 0.7, 0.3, f"{v:,}", size=9, color=MUTED, align=PP_ALIGN.RIGHT)
for i, (yr, v) in enumerate(zip(YRS, RAIN)):
    h = v / VMAX * CH_
    c = "BF812D" if yr < 2010 else "2B8CBE"
    box(s, f"bar{i}", X0 + i * bw + bw * 0.14, Y0 - h, bw * 0.72, h, fill=c, shape=MSO_SHAPE.RECTANGLE)
    if i % 3 == 0 or yr == 2010:
        txt(s, f"yr{i}", X0 + i * bw - 0.15, Y0 + 0.05, bw + 0.3, 0.25, str(yr), size=9, color=MUTED, align=PP_ALIGN.CENTER)
txt(s, "yl", 0.5, 1.7, 3.5, 0.3, "annual rainfall, mm (area mean, Uttarakhand)", size=10, color=MUTED)
mb = 826.1 / VMAX * CH_
ma = 1478.1 / VMAX * CH_
line(s, "mean_b", X0, Y0 - mb, X0 + 9 * bw, Y0 - mb, color="F3C66B", w=1.75, dash="dash")
line(s, "mean_a", X0 + 9 * bw, Y0 - ma, X0 + CW_, Y0 - ma, color="7CC6F2", w=1.75, dash="dash")
cpx = X0 + 9 * bw
line(s, "cp", cpx, Y0 - CH_ - 0.1, cpx, Y0, color=RED, w=1.5, dash="dash")
txt(s, "cplabel", cpx + 0.08, Y0 - CH_ - 0.15, 2.6, 0.3, "Pettitt change point · 2010", size=10, color=RED, font=HEAD)
txt(s, "mb_l", X0 + 0.05, Y0 - mb - 0.35, 2.4, 0.3, "≈ 826 mm/yr", size=11, color="F3C66B", font=NUM)
txt(s, "ma_l", X0 + CW_ - 1.6, Y0 - ma - 0.36, 1.6, 0.3, "≈ 1,478 mm/yr", size=11, color="7CC6F2", font=NUM)
FACT = [("2010", "Pettitt change point"), ("p = 0.0018", "statistically significant"), ("+79%", "jump in the area mean")]
for i, (v, t) in enumerate(FACT):
    b = box(s, f"fact{i}", 9.1, 1.7 + i * 1.0, 3.65, 0.85, fill=PANEL, radius=0.12)
    label(b, [(v + "   ", {"font": NUM, "size": 22, "color": AMBER}), (t, {"size": 12, "color": MUTED})], margin=0.22)
why = box(s, "why", 9.1, 4.8, 3.65, 1.9, fill=PANEL2, line=AMBER, radius=0.08)
label(why, [[("Why it matters", {"font": HEAD, "color": AMBER, "size": 13})], [("A step this abrupt is more consistent "
            "with a change in the product's inputs than with climate. Data left unaltered; reports flag it; compare "
            "2001–10 with 2011–20.", {"size": 11, "color": MUTED})]], margin=0.22)
AUTO(n, "kicker", "fade", 0.1, 0.5)
AUTO(n, "title", "fade", 0.2, 0.6)
AUTO(n, "yl", "fade", 0.5, 0.4)
for v in (0, 500, 1000, 1500, 2000):
    AUTO(n, f"gl{v}", "wipe", 0.5, 0.6, dir=4)
    AUTO(n, f"gt{v}", "fade", 0.6, 0.4)
for i in range(20):
    (CLICK(n, f"bar{i}", "wipe", 0.35, dir=3) if i == 0 else WITH(n, f"bar{i}", "wipe", 0.35, dir=3, delay=0.09 * i))
    if f"yr{i}" in [sh.name for sh in s.shapes]:
        WITH(n, f"yr{i}", "fade", 0.3, delay=0.09 * i)
CLICK(n, "mean_b", "wipe", 0.6, dir=4)
WITH(n, "mb_l", "fade", 0.4, delay=0.3)
AFTER(n, "mean_a", "wipe", 0.6, dir=4)
WITH(n, "ma_l", "fade", 0.4, delay=0.3)
CLICK(n, "cp", "wipe", 0.5, dir=1)
WITH(n, "cplabel", "fade", 0.4, delay=0.3)
for i in range(3):
    AFTER(n, f"fact{i}", "fly", 0.4, dir=2)
CLICK(n, "why", "fade", 0.6)
nav(d, s, n)
footer(s, n, ACT[4])
d.trans(n, 2817, 1.0)
d.notes(s, """
SAY: Something we didn't go looking for. Area-mean annual CHIRPS rainfall over Uttarakhand.
CLICK 1: the bars grow year by year. CLICK 2: the means before and after — about 826 against about 1,478 mm a year.
CLICK 3: the Pettitt test puts the change at 2010, p = 0.0018, a 79% jump.
CLICK 4: a jump this sudden looks like a change in the product's station inputs rather than a change in climate. We
did not alter the data — the reports flag it, and users can compare 2001–10 with 2011–20.
NEXT: "So where is this useful?"
""")

# ====================================================================== 23 APPLICATIONS
s, n = d.slide()
bg_kenburns(d, s, n, M / "sat_tehri.jpg", name="bg_sat", darken=0.72, drift=(0.04, -0.03), dur=22, grad=None)
kicker(s, "Act IV  ·  Applications and impact")
title(s, "Where HillScope AI helps", size=30)
APPS = [("◎", "Field-survey prioritisation", "Rank catchments that differ from their peers for a closer look."),
        ("⇄", "Planning by analogy", "Find catchments that behave like a well-studied one."),
        ("⚑", "Data-quality auditing", "Automatic checks — like the CHIRPS change point — catch input problems."),
        ("▤", "Reproducible reports", "Five-page PDF for any area, with provenance and licences."),
        ("✎", "Research & education", "Open data, open methods and a transparent baseline.")]
for i, (g, t, dsc) in enumerate(APPS):
    x = 0.6 + i * 2.48
    b = box(s, f"app{i}", x, 2.2, 2.3, 3.3, fill=PANEL, alpha=0.85, line=LINE, radius=0.08)
    label(b, [[(g, {"size": 28, "color": CYAN})], [(t, {"font": HEAD, "size": 15})], [(dsc, {"size": 12, "color": MUTED})]],
          anchor=MSO_ANCHOR.TOP, margin=0.22)
nw = box(s, "notwarn", 0.6, 5.85, 12.1, 0.6, fill=BG, alpha=0.6, line=AMBER, radius=0.3)
label(nw, "A screening and exploration aid — not a forecast and not an early-warning system.", size=13, color=AMBER,
      align=PP_ALIGN.CENTER)
AUTO(n, "kicker", "fade", 0.1, 0.5)
AUTO(n, "title", "fade", 0.2, 0.6)
for i in range(5):
    (CLICK if i == 0 else AFTER)(n, f"app{i}", "rise", 0.5)
AFTER(n, "notwarn", "fade", 0.5)
nav(d, s, n)
footer(s, n, ACT[4])
d.trans(n, 3849, 1.1)
d.notes(s, """
SAY: Five realistic uses. Prioritising field surveys. Planning by analogy from well-studied catchments. Auditing
input data. Reproducible area reports. And research and teaching.
CLICK: the cards build in sequence, ending with the reminder: screening, not forecasting.
NEXT: "Just as important — what it can't do."
""")

# ====================================================================== 24 LIMITATIONS & FUTURE (split)
s, n = d.slide()
bg_grid(d, s, n)
kicker(s, "Act IV  ·  Limitations and future work")
title(s, "What limits it — and what would fix it", size=30)
line(s, "split", 6.67, 1.7, 6.67, 6.7, color=LINE, w=1.25)
txt(s, "lh", 0.6, 1.65, 5.8, 0.4, "LIMITATIONS", size=12, color=RED, font=HEAD, char=3)
txt(s, "fh", 7.0, 1.65, 5.8, 0.4, "FUTURE WORK (proposed)", size=12, color=TEAL, font=HEAD, char=3)
LIM = [("Coarse flood records", "district-level matching; small effects"), ("No measured river discharge", "response features are estimates"),
       ("CHIRPS inhomogeneity", "step around 2009–2010"), ("ERA5 spatial resolution", "0.25° too coarse for cloudbursts"),
       ("Subjective selection weights", "fixed in advance, still a judgement"), ("Exposure is not risk", "built-up land ≠ buildings at risk")]
FUT = [("Catchment-level event inventory", "locate events to valleys"), ("Gauged discharge test basins", "check the response proxies"),
       ("Second rainfall product", "cross-check the CHIRPS step"), ("Uncertainty analysis", "multi-seed runs, confidence"),
       ("PostGIS storage", "scale and share the data"), ("More Himalayan states", "extend beyond two states")]
for i, ((lt, ld), (ft, fd)) in enumerate(zip(LIM, FUT)):
    y = 2.15 + i * 0.75
    txt(s, f"l{i}", 0.6, y, 5.8, 0.7, [[("⚠  ", {"color": RED}), (lt, {"font": HEAD, "size": 14})], [(ld, {"size": 11, "color": MUTED})]])
    txt(s, f"f{i}", 7.0, y, 5.8, 0.7, [[("→  ", {"color": TEAL}), (ft, {"font": HEAD, "size": 14})], [(fd, {"size": 11, "color": MUTED})]])
AUTO(n, "kicker", "fade", 0.1, 0.5)
AUTO(n, "title", "fade", 0.2, 0.6)
AUTO(n, "split", "wipe", 0.6, 0.8, dir=1)
AUTO(n, "lh", "fade", 0.9, 0.4)
AUTO(n, "fh", "fade", 0.9, 0.4)
for i in range(6):
    (CLICK if i % 2 == 0 else AFTER)(n, f"l{i}", "fly", 0.4, dir=4)
    WITH(n, f"f{i}", "fly", 0.4, dir=2, delay=0.15)
nav(d, s, n)
footer(s, n, ACT[4])
d.trans(n, 3853, 0.9)
d.notes(s, """
SAY: Each limitation on the left has a matching fix on the right. Flood records are coarse — so build a
catchment-level inventory. No measured discharge — so test the proxies on a few gauged basins. The CHIRPS step —
cross-check with a second rainfall product. ERA5 is too coarse and the selection weights are a judgement — add
uncertainty analysis. And built-up land is exposure, not risk.
CLARIFY: everything on the right is proposed, not implemented.
NEXT: "Let me finish with the one idea to remember."
""")

# ====================================================================== 25 CONCLUSION
s, n = d.slide()
video_slot(s, n, VIDEO_END)
pic(s, "grad", M / "grad_left.png", 0, 0, w=W, h=H)
kicker(s, "Conclusion", y=1.4)
CON = [("Understand", "catchment behaviour.", TEAL), ("Discover", "unusual patterns.", AMBER), ("Investigate", "with evidence.", CYAN)]
for i, (a, b_, c) in enumerate(CON):
    txt(s, f"con{i}", 0.8, 1.9 + i * 0.95, 9, 0.9, [(a + " ", {"font": HEAD, "color": c}), (b_, {"font": LIGHT})], size=38)
disc = box(s, "disc", 0.8, 5.25, 8.2, 0.95, fill=BG, alpha=0.55, line=LINE, radius=0.15)
label(disc, "HillScope AI is an exploratory unsupervised analysis platform, not a flood prediction or early-warning system.",
      size=13, color=MUTED, margin=0.3)
AUTO(n, "kicker", "fade", 0.4, 0.6)
for i in range(3):
    AUTO(n, f"con{i}", "wipe", 1.0 + 0.9 * i, 0.8, dir=4)
AUTO(n, "disc", "fade", 4.0, 0.8)
nav(d, s, n)
footer(s, n, "Conclusion")
d.trans(n, 1793, 1.5)
d.notes(s, """
SAY: Three words to remember. Understand catchment behaviour. Discover unusual patterns. Investigate with evidence.
And the disclaimer, which matters: HillScope AI is an exploratory unsupervised analysis platform — not a flood
prediction or early-warning system.
VISUAL: moving real satellite imagery of the Tehri sub-basin with elevation contours.
NEXT: "Thank you — references and questions."
""")

# ====================================================================== 26 REFERENCES & QUESTIONS
s, n = d.slide()
bg_contours(d, s, n, img="contours_soft.png", drift=(0.02, 0.012), dur=22)
box(s, "bg_dim", 0, 0, W, H, fill=BG, alpha=0.5, shape=MSO_SHAPE.RECTANGLE)
kicker(s, "References  ·  click a DOI")
REF = [("Lehner & Grill 2013 — HydroSHEDS/HydroBASINS", "10.1002/hyp.9740"), ("Funk et al. 2015 — CHIRPS", "10.1038/sdata.2015.66"),
       ("Hersbach et al. 2020 — ERA5", "10.1002/qj.3803"), ("Muñoz-Sabater et al. 2021 — ERA5-Land", "10.5194/essd-13-4349-2021"),
       ("Zanaga et al. 2022 — ESA WorldCover 2021", "10.5281/zenodo.7254221"), ("Poggio et al. 2021 — SoilGrids 2.0", "10.5194/soil-7-217-2021"),
       ("Saharia et al. 2021 — India Flood Inventory", "10.1007/s11069-021-04698-6"), ("Liu et al. 2008 — Isolation Forest", "10.1109/ICDM.2008.17"),
       ("Breunig et al. 2000 — LOF", "10.1145/342009.335388"), ("Campello et al. 2013 — HDBSCAN", "10.1007/978-3-642-37456-2_14"),
       ("Pettitt 1979 — change-point test", "10.2307/2346729"), ("Dimri et al. 2017 — Cloudbursts in Indian Himalayas", "10.1016/j.earscirev.2017.03.006")]
for i, (t, doi) in enumerate(REF):
    tb = txt(s, f"ref{i}", 0.6, 0.9 + i * 0.47, 6.6, 0.45, [[(t, {"size": 12})], [("doi.org/" + doi, {"size": 9, "color": CYAN})]])
    d.link(n, tb.name, "https://doi.org/" + doi)
txt(s, "refnote", 0.6, 6.6, 6.6, 0.3, "Full list of 31 references in the accompanying IEEE paper.", size=10, color=DIM)
txt(s, "q", 7.8, 2.2, 5.0, 1.2, "Questions?", size=54, font=HEAD)
txt(s, "contact", 7.8, 3.5, 5.0, 1.0, [[("[Presenter name]  ·  [email@domain]", {})], [("Code: [repository URL]", {})]], size=14, color=MUTED)
home = box(s, "back_home", 7.8, 4.7, 2.3, 0.5, fill=PANEL2, line=CYAN, radius=0.5)
label(home, "⌂  Back to start", size=12, align=PP_ALIGN.CENTER, margin=0.05)
d.link(n, "back_home", 1)
ov = box(s, "back_overview", 10.25, 4.7, 2.5, 0.5, fill=PANEL2, line=CYAN, radius=0.5)
label(ov, "☰  Overview", size=12, align=PP_ALIGN.CENTER, margin=0.05)
d.link(n, "back_overview", 4)
AUTO(n, "kicker", "fade", 0.1, 0.5)
for i in range(len(REF)):
    AUTO(n, f"ref{i}", "fade", 0.3 + 0.06 * i, 0.4)
AUTO(n, "q", "fadedzoom", 1.2, 0.8)
AUTO(n, "contact", "fade", 1.8, 0.6)
AUTO(n, "back_home", "fade", 2.1, 0.4)
AUTO(n, "back_overview", "fade", 2.2, 0.4)
footer(s, n, "References")
d.trans(n, 3849, 1.2)
d.notes(s, """
SAY: Thank you. The key data and method references are here — every DOI is clickable — and the full list is in the
paper. I'm happy to take questions, or to jump back to any part: the buttons return to the start or the overview.
""")

d.finish(OUT / "cine_base.pptx")
print("slides", len(d.slides), "anims", len(d.spec["anims"]), "interactive", len(d.spec["interactive"]), "links", len(d.links))
