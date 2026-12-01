"""Build the HillScope AI deck (editable native shapes, charts, genuine screenshots, links, notes).

Animations, transitions and prev/next actions are written to build/anim_spec.json and applied natively
through PowerPoint COM by apply_animations.ps1.
"""
import json
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
A = ROOT / "assets" / "processed"
BUILD = ROOT / "build"
BUILD.mkdir(exist_ok=True)
PEER = json.loads((ROOT / "assets" / "peer_4120725690.json").read_text(encoding="utf-8"))

# ------------------------------------------------------------------ design tokens
BG = "0B1016"
PANEL = "121B26"
PANEL2 = "18232F"
LINE = "26333F"
TEXT = "EEF3F7"
MUTED = "93A1AE"
TEAL = "2DD4BF"
TEAL_D = "0F766E"
AMBER = "F5A623"
RED = "E8412C"
CRIMSON = "B3121F"
SKY = "4FB3FF"
GREY = "8A96A3"
HEAD = "Segoe UI Semibold"
BODY = "Segoe UI"
LIGHT = "Segoe UI Light"
NUM = "Bahnschrift"

W, H = 13.333, 7.5
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(W), Inches(H)
BLANK = prs.slide_layouts[6]

SPEC = {"anims": [], "transitions": {}, "actions": [], "interactive": [], "video": None}
LINKS = []  # (slide_idx, shape, target_slide_idx | url)
SLIDES = []


def rgb(h):
    return RGBColor.from_string(h)


def new_slide(bg=BG, image=None, image_name="bg"):
    s = prs.slides.add_slide(BLANK)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = rgb(bg)
    SLIDES.append(s)
    if image:
        p = s.shapes.add_picture(str(A / image), 0, 0, Inches(W), Inches(H))
        p.name = image_name
    return s, len(SLIDES)


def txt(s, name, x, y, w, h, runs, size=16, color=TEXT, font=BODY, bold=False, align=PP_ALIGN.LEFT,
        anchor=MSO_ANCHOR.TOP, spacing=None, line=None, margin=0):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(margin)
    tf.margin_top = tf.margin_bottom = Inches(0.02)
    paras = runs if isinstance(runs, list) and runs and isinstance(runs[0], list) else [runs]
    for i, pr in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        if line:
            p.line_spacing = line
        if spacing:
            p.space_after = Pt(spacing)
        if isinstance(pr, str):
            pr = [(pr, {})]
        for t, o in pr:
            r = p.add_run()
            r.text = t
            f = r.font
            f.size = Pt(o.get("size", size))
            f.bold = o.get("bold", bold)
            f.italic = o.get("italic", False)
            f.name = o.get("font", font)
            f.color.rgb = rgb(o.get("color", color))
    return tb


def box(s, name, x, y, w, h, fill=PANEL, line=None, radius=0.08, shape=MSO_SHAPE.ROUNDED_RECTANGLE, lw=1.0,
        alpha=None):
    sh = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.name = name
    sh.shadow.inherit = False
    if fill:
        sh.fill.solid()
        sh.fill.fore_color.rgb = rgb(fill)
        if alpha is not None:
            sf = sh.fill._xPr.find(qn("a:solidFill"))
            clr = sf[0]
            a = etree.SubElement(clr, qn("a:alpha"))
            a.set("val", str(int(alpha * 100000)))
    else:
        sh.fill.background()
    if line:
        sh.line.color.rgb = rgb(line)
        sh.line.width = Pt(lw)
    else:
        sh.line.fill.background()
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        sh.adjustments[0] = radius
    sh.text_frame.text = ""
    return sh


def label_in(sh, runs, size=14, color=TEXT, font=BODY, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.MIDDLE,
             margin=0.14):
    tf = sh.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(margin)
    tf.margin_top = tf.margin_bottom = Inches(0.06)
    paras = runs if isinstance(runs, list) and runs and isinstance(runs[0], list) else [runs]
    for i, pr in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        if isinstance(pr, str):
            pr = [(pr, {})]
        for t, o in pr:
            r = p.add_run()
            r.text = t
            r.font.size = Pt(o.get("size", size))
            r.font.bold = o.get("bold", bold)
            r.font.name = o.get("font", font)
            r.font.color.rgb = rgb(o.get("color", color))
    return sh


def pic(s, name, img, x, y, w=None, h=None, rounded=True, border=LINE, crop=None):
    p = s.shapes.add_picture(str(A / img), Inches(x), Inches(y), Inches(w) if w else None, Inches(h) if h else None)
    p.name = name
    if crop:
        p.crop_left, p.crop_top, p.crop_right, p.crop_bottom = crop
    if rounded:
        p.auto_shape_type = MSO_SHAPE.ROUNDED_RECTANGLE
        geom = p._element.spPr.find(qn("a:prstGeom"))
        av = geom.find(qn("a:avLst"))
        if av is None:
            av = etree.SubElement(geom, qn("a:avLst"))
        gd = etree.SubElement(av, qn("a:gd"))
        gd.set("name", "adj")
        gd.set("fmla", "val 4000")
    if border:
        p.line.color.rgb = rgb(border)
        p.line.width = Pt(1)
    return p


def arrow(s, name, x1, y1, x2, y2, color=TEAL, w=2.0, dash=False):
    c = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.name = name
    c.line.color.rgb = rgb(color)
    c.line.width = Pt(w)
    ln = c.line._get_or_add_ln()
    te = etree.SubElement(ln, qn("a:tailEnd"))
    te.set("type", "triangle")
    te.set("w", "med")
    te.set("len", "med")
    if dash:
        pd = etree.SubElement(ln, qn("a:prstDash"))
        pd.set("val", "dash")
        ln.remove(pd)
        ln.insert(1, pd)
    return c


def header(s, n, tag, title, color=TEXT):
    txt(s, "tag", 0.6, 0.42, 9, 0.3, tag.upper(), size=11, color=TEAL, font=HEAD)
    txt(s, "title", 0.6, 0.68, 12.1, 0.8, title, size=30, color=color, font=HEAD)


def chrome(s, n):
    txt(s, "footer", 0.6, 7.02, 6, 0.3, [("HillScope AI", {"font": HEAD}), (f"   ·   {n:02d}", {})], size=10,
        color=MUTED)
    for i, (nm, glyph) in enumerate((("nav_prev", "‹"), ("nav_menu", "☰"), ("nav_next", "›"))):
        b = box(s, nm, 11.68 + i * 0.46, 6.93, 0.38, 0.38, fill=PANEL2, line=LINE, radius=0.3)
        label_in(b, glyph, size=13 if glyph != "☰" else 11, color=MUTED, align=PP_ALIGN.CENTER, margin=0)
    SPEC["actions"] += [{"slide": n, "shape": "nav_prev", "action": 2}, {"slide": n, "shape": "nav_next", "action": 1}]
    LINKS.append((n, "nav_menu", 2))


def anim(n, shape, fx="fade", trig="click", delay=0.0, dur=0.5, dir=None, level=None, path=None, exit=False,
         scale=None, reverse=False):
    SPEC["anims"].append({"slide": n, "shape": shape, "fx": fx, "trig": trig, "delay": delay, "dur": dur,
                          "dir": dir, "level": level, "path": path, "exit": exit, "scale": scale,
                          "reverse": reverse})


def trans(n, effect, dur=0.8):
    SPEC["transitions"][str(n)] = {"effect": effect, "dur": dur}


def notes(s, text):
    s.notes_slide.notes_text_frame.text = text.strip()


def chip(s, name, x, y, text, color=TEAL, w=None, size=12):
    w = w or (0.34 + 0.093 * len(text) * size / 12)
    b = box(s, name, x, y, w, 0.36, fill=PANEL2, line=LINE, radius=0.5)
    label_in(b, [(text, {"color": color})], size=size, align=PP_ALIGN.CENTER, margin=0.05)
    b.text_frame.word_wrap = False
    return w


def style_chart(ch, colors, size=12, legend=True, gridcolor="26333F"):
    ch.font.size = Pt(size)
    ch.font.color.rgb = rgb(MUTED)
    ch.font.name = BODY
    ch.has_legend = legend
    if legend:
        ch.legend.position = XL_LEGEND_POSITION.TOP
        ch.legend.include_in_layout = False
        ch.legend.font.color.rgb = rgb(TEXT)
        ch.legend.font.size = Pt(size)
    va = ch.value_axis
    va.has_major_gridlines = True
    va.major_gridlines.format.line.color.rgb = rgb(gridcolor)
    va.format.line.fill.background()
    va.tick_labels.font.color.rgb = rgb(MUTED)
    ca = ch.category_axis
    ca.format.line.color.rgb = rgb(LINE)
    ca.tick_labels.font.color.rgb = rgb(TEXT)
    for ser, c in zip(ch.plots[0].series, colors):
        ser.format.fill.solid()
        ser.format.fill.fore_color.rgb = rgb(c)
        ser.format.line.fill.background()




def layered_chart(s, n, name, ctype, cats, series, colors, x, y, w, h, size=11, gap=60, fmt="0.00",
                  pos=XL_LABEL_POSITION.OUTSIDE_END, label_color=TEXT, vmax=None, show_value_axis=False,
                  fx="fade", dir=None, first="click", legend_y=None, label_size=None):
    """One native chart per series, stacked exactly on top of each other: each layer shows one series
    (the others are transparent), so the series can be revealed one by one with native animations."""
    for k, (sname, _vals) in enumerate(series):
        cd = CategoryChartData()
        cd.categories = cats
        for sn_, vals in series:
            cd.add_series(sn_, vals)
        gf = s.shapes.add_chart(ctype, Inches(x), Inches(y), Inches(w), Inches(h), cd)
        gf.name = f"{name}_s{k}"
        ch = gf.chart
        style_chart(ch, colors, size=size, legend=False)
        ch.plots[0].gap_width = gap
        if ctype in (XL_CHART_TYPE.BAR_STACKED, XL_CHART_TYPE.COLUMN_STACKED):
            ch.plots[0].overlap = 100
        if vmax:
            ch.value_axis.maximum_scale = vmax
        ch.value_axis.minimum_scale = 0
        if not show_value_axis:
            ch.value_axis.visible = False
            ch.value_axis.has_major_gridlines = False
        for j, ser in enumerate(ch.plots[0].series):
            if j != k:
                ser.format.fill.background()
                ser.format.line.fill.background()
            else:
                if fmt is not None:
                    dl = ser.data_labels
                    dl.show_value = True
                    dl.number_format = fmt
                    dl.number_format_is_linked = False
                    dl.position = pos
                    dl.font.size = Pt(label_size or size)
                    dl.font.color.rgb = rgb(label_color)
        trig = first if k == 0 else "click"
        anim(n, gf.name, fx, trig, dir=dir, dur=0.6)
    if legend_y is not None:
        lx = x + 0.1
        for k, (sname, _v) in enumerate(series):
            sw = box(s, f"{name}_lg{k}", lx, legend_y + 0.07, 0.18, 0.18, fill=colors[k], radius=0.2)
            t = txt(s, f"{name}_lt{k}", lx + 0.26, legend_y, 3.2, 0.32, sname, size=12, color=TEXT)
            lx += 0.5 + 0.085 * len(sname)
            anim(n, sw.name, "fade", "with", dur=0.3)
            anim(n, t.name, "fade", "with", dur=0.3)

# =================================================================== 1 COVER
s, n = new_slide(image="cover.jpg", image_name="!!bg")
txt(s, "tag", 0.8, 1.75, 8, 0.35, "UNSUPERVISED GEOSPATIAL MACHINE LEARNING  ·  WESTERN HIMALAYA", size=12,
    color=TEAL, font=HEAD)
txt(s, "!!brand", 0.8, 2.12, 8, 1.25, "HillScope AI", size=66, font=HEAD)
txt(s, "tagline", 0.8, 3.45, 6.6, 1.2, "Which Himalayan valleys behave alike — and which ones don't?", size=26,
    font=LIGHT, line=1.05)
txt(s, "sub", 0.8, 4.72, 6.4, 0.8, "Behaviour discovery and peer-relative anomaly screening of hill catchments "
    "for flash-flood susceptibility in Uttarakhand and Himachal Pradesh", size=14, color=MUTED)
x = 0.8
for i, t in enumerate(("708 hill catchments", "36 features", "5 clustering algorithms", "3 anomaly detectors")):
    x += chip(s, f"chip{i}", x, 5.78, t, size=12) + 0.14
txt(s, "presenter", 0.8, 6.72, 7, 0.35, "[Presenter name]  ·  [Department, Institution]  ·  [Date]", size=12,
    color=MUTED)
anim(n, "!!bg", "fade", "with", dur=1.6)
anim(n, "tag", "fade", "after", delay=0.1, dur=0.6)
anim(n, "!!brand", "fadedzoom", "after", dur=0.9)
anim(n, "tagline", "wipe", "after", dir=4, dur=0.8)
anim(n, "sub", "fade", "after", dur=0.6)
for i in range(4):
    anim(n, f"chip{i}", "rise", "after" if i == 0 else "with", delay=0.12 * i, dur=0.5)
anim(n, "presenter", "fade", "after", dur=0.5)
trans(n, 3849, 1.0)
notes(s, """
WHAT TO SAY: Flash floods in the Himalaya hit small, steep valleys that almost nobody measures. HillScope AI
does not try to predict floods. It asks a narrower question we can answer honestly: which hill catchments behave
alike, and which behave unlike their peers?
SHOWS: the real Tehri sub-basin result from the app, with flagged catchments in red and orange.
TRANSITION: "Here is how the next twenty minutes are organised."
""")

# =================================================================== 2 CONTENTS (clickable)
s, n = new_slide()
p = s.shapes.add_picture(str(A / "cover.jpg"), Inches(7.55), 0, Inches(5.78), Inches(H))
p.name = "!!bg"
p.crop_left, p.crop_right = 0.38, 0.19
txt(s, "!!brand", 0.6, 0.42, 4, 0.4, "HillScope AI", size=14, font=HEAD, color=TEAL)
txt(s, "title", 0.6, 0.78, 6.5, 0.8, "What we'll cover", size=34, font=HEAD)
txt(s, "hint", 0.6, 1.55, 6.5, 0.4, "Click any section to jump there. ☰ on every slide brings you back.", size=13,
    color=MUTED)
TOC = [("01", "The problem", "Why Himalayan flash floods are hard to study", 3),
       ("02", "Our solution", "What HillScope AI does and why", 6),
       ("03", "Architecture", "Stack, system design, end-to-end flow", 9),
       ("04", "Method", "Data, behaviour discovery, anomaly detection", 12),
       ("05", "Live demo", "Interface, user journey, a real run", 16),
       ("06", "Results", "What the data actually showed", 19),
       ("07", "Impact & next steps", "Uses, limitations, roadmap", 21)]
for i, (num, t, d, tgt) in enumerate(TOC):
    b = box(s, f"toc{i}", 0.6, 2.05 + i * 0.68, 6.5, 0.58, fill=PANEL, line=LINE, radius=0.18)
    label_in(b, [(f"{num}   ", {"color": TEAL, "font": NUM, "size": 16}), (t, {"font": HEAD, "size": 16}),
                 (f"   {d}", {"color": MUTED, "size": 12})], align=PP_ALIGN.LEFT, margin=0.22)
    LINKS.append((n, f"toc{i}", tgt))
    anim(n, f"toc{i}", "fly", "after" if i == 0 else "with", delay=0.07 * i, dur=0.45, dir=4)
chrome(s, n)
trans(n, 3849, 1.2)  # Morph written into the XML by finalize_morph.py
notes(s, """
WHAT TO SAY: Seven parts: the problem, our solution, the architecture, the method, a live demo on real data,
the results (including the ones that did not favour us), and where it goes next.
INTERACTIVE: each row is a hyperlink. The ☰ button on every slide returns here.
TRANSITION: "Let's start with why this problem matters."
""")

# =================================================================== 3 BIG PICTURE
s, n = new_slide(image="bg_himalaya.jpg")
header(s, n, "01 · The problem", "Flash floods strike where nobody is measuring")
txt(s, "lead", 0.6, 1.6, 6.2, 1.1, "Intense monsoon bursts fall on steep, narrow Himalayan valleys. "
    "Water can reach settlements within hours, long before anyone can react.", size=17, color=TEXT, line=1.1)
FACTS = [("Small, steep catchments react fast", "Flash floods concentrate in small basins and are rarely measured "
          "during the event.", "Gaume et al. 2009; Borga et al. 2011"),
         ("Cloudburst rain slips past the gauges", "Short convective bursts are poorly sampled by rain-gauge "
          "networks in the Indian Himalaya.", "Dimri et al. 2017"),
         ("Records are coarse", "The national flood inventory locates most hill-state records only to a "
          "district.", "Saharia et al. 2021 (India Flood Inventory)")]
for i, (t, d, src) in enumerate(FACTS):
    y = 2.95 + i * 1.22
    b = box(s, f"fact{i}", 0.6, y, 6.2, 1.06, fill=PANEL, alpha=0.82, radius=0.12)
    label_in(b, [[(t, {"font": HEAD, "size": 16})], [(d, {"size": 13, "color": MUTED})],
                 [(src, {"size": 10, "color": TEAL})]], anchor=MSO_ANCHOR.MIDDLE, margin=0.22)
    anim(n, f"fact{i}", "wipe", "click", dir=4, dur=0.6)
txt(s, "credit", 9.2, 6.6, 3.9, 0.3, "Imagery © Esri, Maxar, Earthstar Geographics (app screenshot)", size=10,
    color=MUTED, align=PP_ALIGN.RIGHT)
anim(n, "lead", "fade", "after", dur=0.7)
chrome(s, n)
trans(n, 1793, 0.9)
notes(s, """
WHAT TO SAY: This is the actual Himalayan front as our app shows it. Flash floods here are fast and local; the
rain that causes them is often convective and poorly gauged; and the records we have are mostly by district.
SOURCES: Gaume 2009, Borga 2011 (flash floods in small basins); Dimri 2017 (cloudbursts); Saharia 2021 (IFI).
CLICKS: three facts appear one by one.
TRANSITION: "So what exactly is the problem we can solve?"
""")

# =================================================================== 4 PROBLEM STATEMENT
s, n = new_slide()
header(s, n, "01 · The problem", "Many valleys, no gauges, coarse records")
STATS = [("708", "hill catchments", "322 in Uttarakhand + 386 in Himachal Pradesh\n(HydroBASINS level 12, ≥ 500 m, ≥ 10 km²)", TEAL),
         ("0", "discharge series used", "Gauged river flow for small basins is\nrestricted, so the system never relies on it", AMBER),
         ("District", "precision of most flood records", "Uttarakhand: 170 records\n(100 district-level IFI, 63 DFO)", SKY)]
for i, (big, lab, d, c) in enumerate(STATS):
    x = 0.6 + i * 4.1
    b = box(s, f"stat{i}", x, 1.75, 3.85, 2.75, fill=PANEL, radius=0.08)
    label_in(b, [[(big, {"font": NUM, "size": 54, "color": c})], [(lab, {"font": HEAD, "size": 16})],
                 [(d, {"size": 12, "color": MUTED})]], anchor=MSO_ANCHOR.MIDDLE, margin=0.3)
    anim(n, f"stat{i}", "zoom", "click" if i == 0 else "after", dur=0.5)
    anim(n, f"stat{i}", "grow", "after", dur=0.35, scale=106, reverse=True)
q = box(s, "question", 0.6, 4.85, 12.1, 1.75, fill=TEAL_D, alpha=0.35, line=TEAL, radius=0.1)
label_in(q, [[("So we ask a question the data can answer", {"size": 13, "color": TEAL, "font": HEAD})],
             [("Which hill catchments behave alike — and which behave unlike their peers — using only terrain, "
               "rainfall regime and surface properties?", {"size": 20, "font": LIGHT})]], margin=0.35)
anim(n, "question", "wipe", "click", dir=4, dur=0.8)
chrome(s, n)
trans(n, 3855, 0.8)  # push up
notes(s, """
WHAT TO SAY: We analyse 708 hill catchments. We have no discharge measurements for them, and most flood records
only say which district was hit. A supervised "flood predictor" would learn district sizes, not hydrology.
So we reframe the problem as hydrologic similarity: group catchments by behaviour, and find the odd ones out.
NUMBERS: 322 + 386 catchments; 170 Uttarakhand records (100 IFI district-level, 63 DFO) — from the project data.
TRANSITION: "Why not use existing approaches?"
""")

# =================================================================== 5 EXISTING APPROACHES
s, n = new_slide()
header(s, n, "01 · The problem", "Why existing approaches are not enough here")
COLS = [("Supervised flood prediction", "✗", RED,
         ["Needs flood labels per catchment", "Only district labels exist", "Would mostly learn district size and "
          "reporting density"]),
        ("Hydrological models", "✗", RED,
         ["Need calibration against measured river flow", "Discharge for small basins is restricted",
          "Hard to apply to 708 ungauged valleys"]),
        ("Elevation-only zoning", "≈", AMBER,
         ["Simple, transparent and strong in mountains", "Ignores rainfall regime and surface",
          "Still our baseline to beat"])]
for i, (t, mark, c, pts) in enumerate(COLS):
    x = 0.6 + i * 3.05
    b = box(s, f"col{i}", x, 1.75, 2.85, 4.7, fill=PANEL, radius=0.06)
    label_in(b, [[(mark, {"size": 30, "color": c, "font": HEAD})], [(t, {"font": HEAD, "size": 16})], [("", {})]] +
             [[("•  " + p_, {"size": 13, "color": MUTED})] for p_ in pts], anchor=MSO_ANCHOR.TOP, margin=0.25)
    anim(n, f"col{i}", "fly", "click" if i == 0 else "after", dir=11, dur=0.5)
hb = box(s, "ours", 9.85, 1.6, 2.88, 5.0, fill=TEAL_D, alpha=0.45, line=TEAL, lw=1.5, radius=0.06)
label_in(hb, [[("✓", {"size": 30, "color": TEAL, "font": HEAD})], [("HillScope AI", {"font": HEAD, "size": 18})],
              [("similarity-based screening", {"size": 12, "color": TEAL})], [("", {})],
              [("•  Groups valleys by behaviour, no flood labels", {"size": 13})],
              [("•  Explains odd ones against their peers", {"size": 13})],
              [("•  Checks against history afterwards — always next to the elevation baseline", {"size": 13})]],
         anchor=MSO_ANCHOR.TOP, margin=0.25)
anim(n, "ours", "fadedzoom", "click", dur=0.7)
anim(n, "ours", "grow", "after", dur=0.4, scale=104, reverse=True)
chrome(s, n)
trans(n, 3853, 0.8)  # push left
notes(s, """
WHAT TO SAY: Supervised prediction needs labels we do not have. Hydrological models need calibration data that is
restricted. Elevation zoning is simple and surprisingly strong in mountains, so we keep it as the baseline every
result must beat. HillScope fills the gap with similarity-based screening.
NOTE: these are general characteristics of the approaches, not measurements from this project.
TRANSITION: "Here is the solution in one picture."
""")

# =================================================================== 6 INTRODUCING
s, n = new_slide()
header(s, n, "02 · Our solution", "HillScope AI in one picture")
pic(s, "hero", "05_results.jpg", 0.6, 1.6, w=8.0)
CALL = [("1", "Discover behaviour groups", "Five clustering algorithms compete; a rule picks one without seeing floods.", TEAL),
        ("2", "Flag unusual catchments", "Isolation Forest, LOF and a peer-relative score, with explanations.", AMBER),
        ("3", "Check against flood history", "Only afterwards — and always next to an elevation-band baseline.", SKY)]
for i, (k, t, d, c) in enumerate(CALL):
    y = 1.6 + i * 1.55
    b = box(s, f"call{i}", 8.95, y, 3.78, 1.38, fill=PANEL, radius=0.1)
    label_in(b, [[(k + "  ", {"font": NUM, "size": 20, "color": c}), (t, {"font": HEAD, "size": 15})],
                 [(d, {"size": 12, "color": MUTED})]], margin=0.2)
    anim(n, f"call{i}", "fly", "click", dir=2, dur=0.5)
txt(s, "caption", 0.6, 6.15, 8, 0.6, "Real output: Tehri sub-basin, Uttarakhand, 2001–2020 — 48 catchments analysed, "
    "8 flagged. Not a flood forecast.", size=12, color=MUTED)
anim(n, "hero", "fadedzoom", "after", dur=0.8)
anim(n, "caption", "fade", "after", dur=0.5)
chrome(s, n)
trans(n, 3849, 0.9)
notes(s, """
WHAT TO SAY: The screenshot is the real application after a run on the Tehri sub-basin. Three ideas: discover
groups of similar catchments; flag catchments that differ from their group; and only afterwards compare with flood
history against a simple baseline. The red and orange polygons are anomalous catchments — unusual behaviour, not
flood probability.
TRANSITION: "What did we set out to achieve?"
""")

# =================================================================== 7 OBJECTIVES
s, n = new_slide(image="bg_terrain.jpg")
header(s, n, "02 · Our solution", "Four objectives")
OBJ = [("01", "Reproducible features", "36 terrain, rainfall, surface and response features per catchment from "
        "open data — every download logged with URL, time and SHA-256."),
       ("02", "Groups without labels", "Discover behaviour groups with five algorithms and a selection rule that "
        "never sees flood records."),
       ("03", "Explainable anomalies", "Flag catchments that differ from their peers and say which features "
        "drive it."),
       ("04", "Honest evaluation", "Test against historical floods and an elevation baseline; deliver through a "
        "map app and PDF reports.")]
for i, (k, t, d) in enumerate(OBJ):
    x, y = 0.6 + (i % 2) * 6.15, 1.75 + (i // 2) * 2.45
    b = box(s, f"obj{i}", x, y, 5.95, 2.2, fill=PANEL, alpha=0.88, radius=0.08)
    label_in(b, [[(k, {"font": NUM, "size": 30, "color": TEAL})], [(t, {"font": HEAD, "size": 18})],
                 [(d, {"size": 13, "color": MUTED})]], margin=0.3)
    anim(n, f"obj{i}", "rise", "click" if i in (0, 2) else "after", dur=0.5)
chrome(s, n)
trans(n, 1793, 0.8)
notes(s, """
WHAT TO SAY: Four objectives. Reproducibility: every input is fetched from its provider and logged. Discovery
without labels. Explanations that a planner can read. And honest evaluation against flood records and an
elevation baseline, delivered through a web map and PDF reports.
TRANSITION: "Here is what that looks like in the product."
""")

# =================================================================== 8 KEY FEATURES
s, n = new_slide()
header(s, n, "02 · Our solution", "Key features — straight from the app")
FEAT = [("menu_locations.png", "Pick from a list", "25 districts · 46 sub-basins · 115 towns"),
        ("map_aoi.png", "Or draw your area", "rectangle, polygon or one catchment"),
        ("running_log.png", "One RUN button", "live log of real pipeline stages"),
        ("panel_layers.png", "Six thematic layers", "each with resolution and data nature"),
        ("panel_investigation.png", "Explain any catchment", "peer deviations, evidence, report"),
        ("08_reports.jpg", "Reports & provenance", "PDF reports, run history, data sources")]
for i, (img, t, d) in enumerate(FEAT):
    x, y = 0.6 + (i % 3) * 4.1, 1.6 + (i // 3) * 2.62
    fr = box(s, f"ff{i}", x, y, 3.85, 2.42, fill=PANEL, radius=0.06)
    from PIL import Image as PImg
    iw, ih = PImg.open(A / img).size
    bw, bh = 3.85, 1.62
    r_img, r_box = iw / ih, bw / bh
    crop = (0, 0, 0, 1 - r_img / r_box) if r_img < r_box else ((1 - r_box / r_img) / 2, 0, (1 - r_box / r_img) / 2, 0)
    pp = pic(s, f"fi{i}", img, x, y, w=bw, h=bh, crop=crop, border=None)
    txt(s, f"ft{i}", x + 0.2, y + 1.68, 3.5, 0.7, [[(t, {"font": HEAD, "size": 15})], [(d, {"size": 12,
        "color": MUTED})]])
    trig = "click" if i == 0 else "after"
    anim(n, f"ff{i}", "fadedzoom", trig, delay=0.0, dur=0.45)
    anim(n, f"fi{i}", "fade", "with", dur=0.45)
    anim(n, f"ft{i}", "fade", "with", dur=0.45)
chrome(s, n)
trans(n, 3930, 0.8)  # pan
notes(s, """
WHAT TO SAY: Every tile is a genuine screenshot from the running application. A location list instead of free-text
search (25 districts, 46 sub-basins, 115 towns); drawing tools; one RUN button with a live log of the real
pipeline stages; six thematic layers that state resolution and nature; an investigation panel for each catchment;
and reports with provenance.
TRANSITION: "What is it built with?"
""")

# =================================================================== 9 TECH STACK
s, n = new_slide()
header(s, n, "03 · Architecture", "Technology stack")
STACK = [("Frontend", ["React 19", "TypeScript", "Vite 8", "Tailwind CSS 4", "MapLibre GL", "Recharts"], SKY),
         ("Backend API", ["Python", "FastAPI", "Background job executor", "SQLAlchemy", "SQLite (PostgreSQL-ready)"], TEAL),
         ("Machine learning", ["scikit-learn", "hdbscan", "NumPy · pandas", "SciPy statistics"], AMBER),
         ("Geospatial", ["GeoPandas", "Rasterio", "Xarray", "Shapely"], "7CC800"),
         ("Reporting", ["ReportLab", "Matplotlib", "Esri World Imagery tiles"], "C084FC"),
         ("Testing", ["pytest — 72 back-end tests", "Vitest — 10 front-end tests"], GREY)]
for i, (lab, items, c) in enumerate(STACK):
    y = 1.65 + i * 0.83
    b = box(s, f"stk{i}", 0.6, y, 12.1, 0.7, fill=PANEL, radius=0.18)
    t = txt(s, f"stl{i}", 0.85, y + 0.17, 2.4, 0.4, lab, size=15, font=HEAD, color=c)
    x = 3.3
    for j, it in enumerate(items):
        x += chip(s, f"stc{i}_{j}", x, y + 0.17, it, color=TEXT, size=12) + 0.12
    anim(n, f"stk{i}", "wipe", "click" if i == 0 else "after", dir=4, dur=0.45)
    anim(n, f"stl{i}", "fade", "with", dur=0.45)
    for j in range(len(items)):
        anim(n, f"stc{i}_{j}", "fade", "with", delay=0.06 * j, dur=0.35)
chrome(s, n)
trans(n, 3894, 0.9)  # reveal smooth left
notes(s, """
WHAT TO SAY: A Python back end — FastAPI, SQLAlchemy over SQLite, scikit-learn and hdbscan for the ML, GeoPandas,
Rasterio and Xarray for geodata, ReportLab for PDFs. A React and TypeScript front end with MapLibre for the map.
72 back-end and 10 front-end automated tests. No API keys are needed: all data sources are open.
TRANSITION: "How do these pieces talk to each other?"
""")

# =================================================================== 10 ARCHITECTURE (interactive)
s, n = new_slide()
header(s, n, "03 · Architecture", "System architecture")
txt(s, "hint", 8.1, 0.82, 4.6, 0.5, "Click any component to see what it does", size=12, color=TEAL, align=PP_ALIGN.RIGHT)
COMP = {  # name: (x, y, w, h, title, subtitle, color)
    "c_user": (0.6, 2.0, 1.9, 1.0, "User", "browser", GREY),
    "c_front": (0.6, 3.55, 1.9, 1.5, "Frontend", "React · MapLibre map, panels, charts", SKY),
    "c_api": (3.1, 3.55, 2.0, 1.5, "FastAPI", "REST API · layers · reports", TEAL),
    "c_jobs": (5.7, 3.55, 1.9, 1.5, "Job executor", "background runs, real stage log", TEAL),
    "c_pipe": (8.2, 2.0, 4.5, 3.05, "ML pipeline", "", AMBER),
    "c_ext": (8.2, 5.55, 2.4, 1.15, "Open data providers", "HydroSHEDS · Copernicus · CHIRPS · ERA5 · WorldCover · SoilGrids · IFI/DFO", "7CC800"),
    "c_store": (3.1, 5.55, 4.5, 1.15, "Storage", "SQLite runs · run JSON · models · cached data + manifest", "C084FC"),
    "c_out": (3.1, 2.0, 4.5, 1.0, "Outputs", "map layers · anomaly records · PDF assessment reports", SKY),
}
for nm, (x, y, w, h, t, sub, c) in COMP.items():
    b = box(s, nm, x, y, w, h, fill=PANEL, line=c, lw=1.25, radius=0.1)
    if nm == "c_pipe":
        label_in(b, [[(t, {"font": HEAD, "size": 15, "color": c})]], anchor=MSO_ANCHOR.TOP, margin=0.2)
    else:
        label_in(b, [[(t, {"font": HEAD, "size": 15, "color": c})], [(sub, {"size": 11, "color": MUTED})]],
                 margin=0.16)
STEPS = ["Features (36)", "Preprocessing", "Clustering ×5", "Anomaly ×3", "Validation"]
for i, st in enumerate(STEPS):
    b = box(s, f"ps{i}", 8.45 + (i % 2) * 2.1, 2.55 + (i // 2) * 0.8, 1.95, 0.62, fill=PANEL2, radius=0.2)
    if i == 4:
        b.left = Inches(8.45)
        b.width = Inches(4.05)
    label_in(b, st, size=12, align=PP_ALIGN.CENTER, margin=0.05)
ARROWS = [("a1", 1.55, 3.0, 1.55, 3.55), ("a2", 2.5, 4.3, 3.1, 4.3), ("a3", 5.1, 4.3, 5.7, 4.3),
          ("a4", 7.6, 4.3, 8.2, 4.3), ("a5", 9.4, 5.55, 9.4, 5.05), ("a6", 8.2, 6.12, 7.6, 6.12),
          ("a7", 8.2, 2.5, 7.6, 2.5), ("a8", 4.1, 3.0, 4.1, 3.55), ("a9", 3.1, 2.5, 2.5, 2.5)]
for a in ARROWS:
    arrow(s, *a)
ORDER = ["c_user", "a1", "c_front", "a2", "c_api", "a3", "c_jobs", "a4", "c_pipe", "ps0", "ps1", "ps2", "ps3",
         "ps4", "c_ext", "a5", "c_store", "a6", "c_out", "a7", "a8", "a9"]
for i, nm in enumerate(ORDER):
    if nm.startswith("a"):
        anim(n, nm, "wipe", "after", dir=4 if nm in ("a2", "a3", "a4") else (1 if nm in ("a5", "a8") else 2), dur=0.35)
    elif nm.startswith("ps"):
        anim(n, nm, "zoom", "after" if nm == "ps0" else "with", delay=0.08 * int(nm[2]), dur=0.35)
    else:
        anim(n, nm, "fadedzoom", "click" if nm in ("c_user", "c_pipe", "c_ext") else "after", dur=0.45)
INFO = {"c_user": "A planner, student or researcher in a web browser. No installation or API keys.",
        "c_front": "React + MapLibre. Picks the area, starts runs, shows anomalies on real HydroBASINS polygons, "
                   "layers and charts.",
        "c_api": "FastAPI back end: /api/clustering/run, /api/anomalies, /api/layers, /api/reports/assessment and more.",
        "c_jobs": "Runs the pipeline on a background thread; each stage reports real progress that the UI shows verbatim.",
        "c_pipe": "Feature engineering → preprocessing → five clustering algorithms → three anomaly detectors → "
                  "post-hoc validation.",
        "c_ext": "Every file comes from its provider, is cached, and is logged with URL, time and SHA-256.",
        "c_store": "Runs are stored as JSON + joblib model + database row, so every result can be replayed.",
        "c_out": "Map layers at native resolution, ranked anomaly records with explanations, 5-page PDF assessment."}
for nm, t in INFO.items():
    ib = box(s, f"info_{nm}", 0.6, 1.62, 7.0, 0.3, fill=PANEL2, line=TEAL, radius=0.25)
    ib.height = Inches(0.33)
    label_in(ib, [(COMP[nm][4] + ":  ", {"font": HEAD, "color": TEAL}), (t, {})], size=11, margin=0.15)
    ib.top = Inches(1.55)
    ib.width = Inches(12.1)
    SPEC["interactive"].append({"slide": n, "shape": f"info_{nm}", "trigger": nm})
chrome(s, n)
trans(n, 3849, 0.9)
notes(s, """
WHAT TO SAY: The user works in the browser. The React front end calls a FastAPI back end. A run is a background
job: the job executor drives the ML pipeline, which reads cached open data and writes results to storage. Outputs
— layers, anomaly records and PDF reports — flow back to the map.
CLICKS: three clicks build the diagram (user path, pipeline, data/storage/outputs), arrows draw themselves.
INTERACTIVE: in slideshow mode, click any component box to show a one-line explanation; click the banner to hide it.
TRANSITION: "Now let's follow one run from start to finish."
""")
for nm in INFO:
    SPEC["interactive"].append({"slide": n, "shape": f"info_{nm}", "trigger": f"info_{nm}", "exit": True})

# =================================================================== 11 WORKFLOW
s, n = new_slide()
header(s, n, "03 · Architecture", "End-to-end workflow")
WF = [("Choose area", "list, rectangle,\npolygon or catchment"), ("Press RUN", "one button,\nperiod 2001–2020"),
      ("Pipeline runs", "features → clusters\n→ anomalies"), ("See results", "flagged catchments\non the map"),
      ("Investigate", "peer deviations,\nevidence, neighbours"), ("Report", "5-page PDF\nassessment")]
track = box(s, "track", 1.25, 3.38, 10.85, 0.06, fill=LINE, radius=0.5, shape=MSO_SHAPE.RECTANGLE)
anim(n, "track", "wipe", "after", dir=4, dur=0.8)
for i, (t, d) in enumerate(WF):
    cx = 1.25 + i * 2.17
    c = box(s, f"wfc{i}", cx - 0.42, 2.99, 0.84, 0.84, fill=PANEL, line=TEAL, lw=1.5, shape=MSO_SHAPE.OVAL)
    label_in(c, f"{i + 1}", size=20, font=NUM, color=TEAL, align=PP_ALIGN.CENTER, margin=0)
    txt(s, f"wft{i}", cx - 1.0, 4.05, 2.0, 1.2, [[(t, {"font": HEAD, "size": 16})], [(d, {"size": 12,
        "color": MUTED})]], align=PP_ALIGN.CENTER)
    anim(n, f"wfc{i}", "zoom", "after", delay=0.05, dur=0.35)
    anim(n, f"wft{i}", "fade", "with", dur=0.35)
dot = box(s, "pulse", 1.25 - 0.13, 3.28, 0.26, 0.26, fill=AMBER, shape=MSO_SHAPE.OVAL)
anim(n, "pulse", "fade", "click", dur=0.3)
anim(n, "pulse", "path", "after", dur=4.0, path="M 0 0 L 0.8138 0 E")
for i in range(6):
    anim(n, f"wfc{i}", "grow", "with", delay=0.66 * i + 0.1, dur=0.3, scale=118, reverse=True)
txt(s, "wfnote", 0.6, 5.65, 12.1, 0.9, "Every step uses the real back end. The model is fitted on the whole state so "
    "peers and percentiles are regional; results are reported for catchments overlapping the area by at least 20%.",
    size=14, color=MUTED)
anim(n, "wfnote", "fade", "after", dur=0.5)
chrome(s, n)
trans(n, 3853, 0.8)
notes(s, """
WHAT TO SAY: Six steps. Choose an area, press RUN, the pipeline runs, results appear on the map, you investigate a
catchment, and you can download a PDF assessment. The amber dot travels the path to show one run.
TECHNICAL POINT: the model is fitted state-wide so a catchment is always compared with regional peers; the area of
interest only filters what is reported (≥ 20% overlap).
TRANSITION: "Where does the data come from, and what happens to it?"
""")

# =================================================================== 12 DATA PIPELINE
s, n = new_slide()
header(s, n, "04 · Method", "Data sources and processing")
SRC = [("HydroBASINS L12", "catchments"), ("Copernicus GLO-90", "terrain, 90 m"), ("CHIRPS v2.0", "daily rain, 0.05°"),
       ("ERA5 / ERA5-Land", "hourly rain, soil moisture"), ("ESA WorldCover", "land cover, 10 m"),
       ("SoilGrids 2.0", "soil, 250 m"), ("HydroRIVERS", "drainage"), ("IFI v3 · DFO", "flood records — validation only")]
for i, (t, d) in enumerate(SRC):
    b = box(s, f"src{i}", 0.6, 1.62 + i * 0.63, 2.85, 0.53, fill=PANEL, radius=0.2,
            line=(SKY if i == 7 else None))
    label_in(b, [(t, {"font": HEAD, "size": 12}), (f"  {d}", {"size": 10, "color": MUTED})], margin=0.15)
    anim(n, f"src{i}", "fly", "after" if i == 0 else "with", delay=0.05 * i, dur=0.4, dir=4)
STG = [("ingest", "Ingest & cache", "provider downloads, quarterly CHIRPS requests, manifest with URL · time · SHA-256"),
       ("feat", "Feature engineering", "36 features: terrain, rainfall regime, surface, estimated response proxies"),
       ("prep", "Preprocessing", "impute · log1p · prune |ρ| > 0.9 · robust scale · winsorise ±5"),
       ("matrix", "Model-ready matrix", "Uttarakhand: 322 catchments × 32 features")]
for i, (k, t, d) in enumerate(STG):
    x = 4.0 + i * 2.25
    b = box(s, f"stg_{k}", x, 2.85, 2.05, 2.4, fill=PANEL, line=LINE, radius=0.08)
    label_in(b, [[(t, {"font": HEAD, "size": 14, "color": TEAL if i < 3 else AMBER})], [(d, {"size": 11,
        "color": MUTED})]], anchor=MSO_ANCHOR.TOP, margin=0.15)
    anim(n, f"stg_{k}", "fade", "after", dur=0.35)
    if i < 3:
        arrow(s, f"sa{i}", x + 2.05, 4.05, x + 2.25, 4.05)
        anim(n, f"sa{i}", "wipe", "after", dir=4, dur=0.25)
arrow(s, "sa_in", 3.45, 4.05, 4.0, 4.05)
anim(n, "sa_in", "wipe", "after", dir=4, dur=0.25)
for j in range(3):
    pk = box(s, f"pkt{j}", 3.55, 3.95 + (j - 1) * 0.0, 0.2, 0.2, fill=AMBER, shape=MSO_SHAPE.OVAL)
    anim(n, f"pkt{j}", "fade", "click" if j == 0 else "with", delay=0.5 * j, dur=0.2)
    anim(n, f"pkt{j}", "path", "with", delay=0.5 * j, dur=2.6, path="M 0 0 L 0.62 0 E")
    anim(n, f"pkt{j}", "fade", "with", delay=0.5 * j + 2.6, dur=0.2, exit=True)
for i, (k, *_r) in enumerate(STG):
    anim(n, f"stg_{k}", "grow", "with", delay=0.55 + 0.68 * i, dur=0.3, scale=108, reverse=True)
txt(s, "dnote", 4.0, 5.55, 8.7, 1.2, [[("Nothing is invented. ", {"font": HEAD, "color": TEXT}),
    ("A failed download is reported as missing, never replaced. Flood records never enter feature selection, "
     "fitting or model choice.", {})]], size=13, color=MUTED)
anim(n, "dnote", "fade", "after", dur=0.4)
chrome(s, n)
trans(n, 2817, 0.8)  # wipe
notes(s, """
WHAT TO SAY: Seven open datasets feed the features; flood records (IFI, DFO) are held back for validation only.
Data is cached with a provenance manifest. We compute 36 features per catchment, then impute, log-transform skewed
ones, remove near-duplicates (Spearman |ρ| > 0.9) and scale robustly. In Uttarakhand that leaves 322 × 32.
ANALOGY: like preparing ingredients — wash, cut, weigh — before cooking.
CLICK: the amber packets flow through the stages.
TRANSITION: "With the data ready, what is the core idea?"
""")

# =================================================================== 13 CORE IDEA
s, n = new_slide()
header(s, n, "04 · Method", "The core idea: judge each valley against valleys like it")
ana = box(s, "analogy", 0.6, 1.62, 12.1, 0.9, fill=PANEL2, radius=0.2)
label_in(ana, [("Analogy  ", {"font": HEAD, "color": AMBER}), ("A doctor compares a child's height with children of "
               "the same age — not with adults. We compare each catchment with catchments that behave like it.", {})],
         size=15, margin=0.3)
anim(n, "analogy", "fade", "after", dur=0.6)
import random
random.seed(7)
GROUPS = [((2.0, 4.4), TEAL), ((3.4, 3.4), SKY), ((3.6, 5.3), "C084FC")]
for g, ((cx, cy), c) in enumerate(GROUPS):
    for k in range(11):
        x = cx + random.gauss(0, 0.33)
        y = cy + random.gauss(0, 0.26)
        d = box(s, f"g{g}_{k}", x, y, 0.17, 0.17, fill=c, shape=MSO_SHAPE.OVAL)
        anim(n, f"g{g}_{k}", "zoom", "click" if (k == 0 and g == 0) else ("after" if k == 0 else "with"),
             delay=0.03 * k, dur=0.3)
od = box(s, "outlier", 4.65, 4.55, 0.24, 0.24, fill=RED, shape=MSO_SHAPE.OVAL)
anim(n, "outlier", "zoom", "click", dur=0.3)
anim(n, "outlier", "grow", "after", dur=0.4, scale=160, reverse=True)
txt(s, "illus", 0.8, 6.15, 4.6, 0.4, "Illustration only — not project data", size=10, color=MUTED)
IDEAS = [("GROUP", "Behaviour discovery", "Cluster catchments on terrain, rainfall and surface features.", TEAL),
         ("COMPARE", "Peer-relative anomalies", "Flag catchments far from their own group's typical values.", RED),
         ("CHECK", "Post-hoc validation", "Afterwards, compare with flood records — and with elevation bands.", SKY)]
for i, (k, t, d, c) in enumerate(IDEAS):
    b = box(s, f"idea{i}", 6.0, 2.85 + i * 1.3, 6.7, 1.12, fill=PANEL, radius=0.12)
    label_in(b, [[(k + "   ", {"font": NUM, "size": 15, "color": c}), (t, {"font": HEAD, "size": 16})],
                 [(d, {"size": 13, "color": MUTED})]], margin=0.25)
    anim(n, f"idea{i}", "fly", "after" if i < 2 else "click", dir=2, dur=0.45)
chrome(s, n)
trans(n, 3849, 0.9)
notes(s, """
WHAT TO SAY: The analogy: a doctor judges a child's height against children of the same age. We do the same:
first group catchments that behave alike (GROUP), then ask which catchment is far from its group (COMPARE — the red
dot), and only at the end check against flood history and a simple elevation baseline (CHECK).
NOTE: the dots are an illustration, not project data.
TRANSITION: "How exactly do we group them?"
""")

# =================================================================== 14 CLUSTERING
s, n = new_slide()
header(s, n, "04 · Method", "Five algorithms compete — a rule picks, blind to floods")
layered_chart(s, n, "chart_alg", XL_CHART_TYPE.COLUMN_CLUSTERED,
              ["K-Means\nk=3", "Ward\nk=6", "DBSCAN\nk=3", "HDBSCAN\nk=2", "GMM\nk=2"],
              [("Silhouette (separation)", (0.290, 0.156, 0.203, 0.352, 0.271)),
               ("Bootstrap stability (ARI)", (0.93, 0.67, 0.92, 0.74, 0.99))],
              [TEAL, "5B6B7A"], 0.6, 1.95, 6.6, 4.3, size=12, gap=60, vmax=1.1, legend_y=1.6)
txt(s, "chartcap", 0.6, 6.25, 6.6, 0.5, "Uttarakhand, full feature set, 2001–2020. HDBSCAN scores highest on "
    "silhouette but leaves 35% of catchments as noise.", size=11, color=MUTED)
SEL = [("Sweep", "k = 2–8 for K-Means, Ward, GMM; density grids for DBSCAN / HDBSCAN (in 85%-variance PCA space)"),
       ("Score", "silhouette · Davies–Bouldin · Calinski–Harabasz · stability over 15 bootstrap 80% resamples"),
       ("Select", "Q = 0.40·silhouette + 0.35·stability − 0.10·DB/3 − penalties (tiny clusters, noise, k=2, k>6)")]
for i, (k, d) in enumerate(SEL):
    b = box(s, f"sel{i}", 7.55, 1.62 + i * 1.22, 5.15, 1.05, fill=PANEL, radius=0.12)
    label_in(b, [[(f"{i + 1}  {k}", {"font": HEAD, "size": 15, "color": TEAL})], [(d, {"size": 12, "color": MUTED})]],
             margin=0.22)
    anim(n, f"sel{i}", "fly", "click" if i == 0 else "after", dir=2, dur=0.4)
win = box(s, "winner", 7.55, 5.35, 5.15, 0.9, fill=TEAL_D, alpha=0.45, line=TEAL, radius=0.15)
label_in(win, [[("Chosen: K-Means, k = 3", {"font": HEAD, "size": 15})],
               [("silhouette 0.290 · stability 0.93", {"size": 13, "color": TEAL})]], margin=0.22)
anim(n, "winner", "fadedzoom", "after", dur=0.5)
anim(n, "winner", "grow", "after", dur=0.35, scale=105, reverse=True)
chrome(s, n)
trans(n, 1793, 0.8)
notes(s, """
WHAT TO SAY: We do not trust one algorithm. Five compete. Each is swept over its parameters and scored on
separation (silhouette, Davies–Bouldin, Calinski–Harabasz) and on stability — refit on 15 random 80% subsets and
compare with the adjusted Rand index. A composite score Q chooses, with penalties for tiny clusters, too much noise
and trivial two-group splits. Q never sees flood data.
RESULT (real): Uttarakhand chose K-Means k=3, silhouette 0.290, stability 0.93. HDBSCAN had the highest silhouette
(0.352) but called 35% of catchments noise.
CHART: series appear one at a time.
TRANSITION: "Now, how do we spot the unusual ones?"
""")

# =================================================================== 15 ANOMALY DETECTION
s, n = new_slide()
header(s, n, "04 · Method", "Three ways to be unusual")
DET = [("Isolation Forest", "primary", "How few random cuts does it take to isolate this catchment? Rare "
        "combinations isolate fast.", "400 trees · flag if decision function < 0"),
       ("Local Outlier Factor", "secondary", "Is this catchment much lonelier than its nearest neighbours in feature "
        "space?", "20 neighbours · flag if LOF > 1.5"),
       ("Peer deviation", "explainer", "How far is each feature from the typical value of its behaviour group?",
        "robust z (MAD, floored) · top-3 RMS ≥ max(3, P85)")]
for i, (t, role, d, rule) in enumerate(DET):
    b = box(s, f"det{i}", 0.6, 1.62 + i * 1.65, 5.6, 1.48, fill=PANEL, radius=0.1)
    label_in(b, [[(t, {"font": HEAD, "size": 16}), (f"   {role}", {"size": 11, "color": AMBER})],
                 [(d, {"size": 12, "color": MUTED})], [(rule, {"size": 11, "color": TEAL})]], margin=0.22)
    anim(n, f"det{i}", "fly", "click", dir=4, dur=0.45)
ex = box(s, "excard", 6.55, 1.62, 6.15, 4.95, fill=PANEL, radius=0.05)
txt(s, "extitle", 6.8, 1.75, 5.7, 0.7, [[("Real example: catchment 4120725690", {"font": HEAD, "size": 15})],
    [(f"Tehri sub-basin · extreme · compared with {PEER['peer_count']} peers", {"size": 11, "color": MUTED})]])
keys = [c["feature"] for c in PEER["anomaly"]["contributors"]][:4]
comp = sorted([c for c in PEER["comparison"] if c["key"] in keys], key=lambda c: keys.index(c["key"]))
names = {"Sub-daily concentration": "Share of rain in short bursts"}
for i, c in enumerate(comp):
    pp = c["peer"]
    lo, hi = min(pp["p10"], c["value"]), max(pp["p90"], c["value"])
    span = hi - lo
    lo -= span * 0.08
    hi += span * 0.08
    X0, X1 = 6.85, 12.35
    fx = lambda v: X0 + (v - lo) / (hi - lo) * (X1 - X0)  # noqa: E731
    y = 2.75 + i * 0.95
    lab = names.get(c["label"], c["label"])
    unit = c["unit"]
    fmt = (lambda v: f"{v:.2f}") if abs(c["value"]) < 5 else (lambda v: f"{v:.0f}")
    txt(s, f"pl{i}", 6.85, y - 0.36, 5.6, 0.3, [(lab, {"font": HEAD}), (f"  ({unit})   ", {"color": MUTED}),
        (f"{fmt(c['value'])} vs median {fmt(pp['median'])}", {"color": RED if c["value"] < pp["median"] else AMBER})],
        size=12)
    box(s, f"pb{i}", fx(pp["p10"]), y + 0.03, fx(pp["p90"]) - fx(pp["p10"]), 0.14, fill="3A4754", radius=0.5)
    box(s, f"pi{i}", fx(pp["p25"]), y, fx(pp["p75"]) - fx(pp["p25"]), 0.2, fill="6B7B8A", radius=0.3)
    box(s, f"pm{i}", fx(pp["median"]) - 0.015, y - 0.06, 0.03, 0.32, fill=TEXT, shape=MSO_SHAPE.RECTANGLE)
    dv = box(s, f"pv{i}", fx(c["value"]) - 0.1, y, 0.2, 0.2, fill=RED, line="FFFFFF", lw=1, shape=MSO_SHAPE.OVAL)
    shift = (fx(c["value"]) - fx(pp["median"])) / W
    for part in ("pl", "pb", "pi", "pm"):
        anim(n, f"{part}{i}", "fade", "click" if (i == 0 and part == "pl") else ("after" if part == "pl" else "with"),
             dur=0.35)
    anim(n, f"pv{i}", "fade", "after", dur=0.2)
    anim(n, f"pv{i}", "path", "with", dur=1.0, path=f"M {-shift:.4f} 0 L 0 0 E")
txt(s, "exleg", 6.85, 6.15, 5.7, 0.35, "bar = peer 10–90% · dark = 25–75% · tick = median · red dot = this catchment",
    size=10, color=MUTED)
for nm in ("excard", "extitle", "exleg"):
    anim(n, nm, "fade", "click" if nm == "excard" else "with", dur=0.4)
chrome(s, n)
trans(n, 3894, 0.9)
notes(s, """
WHAT TO SAY: Three detectors answer three questions. Isolation Forest: how easy is it to isolate this catchment
with random cuts? LOF: is it much lonelier than its neighbours? Peer deviation: which features are far from its own
group's typical values — this one gives the explanation.
REAL EXAMPLE: catchment 4120725690 in the Tehri sub-basin (extreme). Against 105 peers it has much lower monsoon
soil moisture (0.22 vs 0.39), lower soil organic carbon (51 vs 91 g/kg), more rain in short bursts (0.29 vs 0.21)
and gentler slopes (23° vs 31°). Each red dot slides from the peer median to the catchment's real value.
CAVEAT: two of these drivers are model-derived; a flag means "look closer", not "danger".
TRANSITION: "Let's see it in the application."
""")

# =================================================================== 16 INTERFACE
s, n = new_slide()
header(s, n, "05 · Live demo", "The interface")
hero = pic(s, "ui", "05_results.jpg", 0.6, 1.55, w=9.1)
sc = 9.1 / 2400
y0 = 1.55
MARK = [("m1", (300, 34), "Location list & period"), ("m2", (1160, 34), "One RUN button"),
        ("m3", (1300, 330), "Flagged catchments on real polygons"), ("m4", (2160, 330), "Results: analysed · anomalous · extreme, ranked"),
        ("m5", (900, 1325), "Legend, data credits, run id"), ("m6", (2050, 34), "Map · Analysis · Validate · Reports")]
for i, (nm, (px, py), t) in enumerate(MARK):
    cx, cy = 0.6 + px * sc, y0 + py * sc
    m = box(s, nm, cx - 0.19, cy - 0.19, 0.38, 0.38, fill=AMBER, line="FFFFFF", lw=1.25, shape=MSO_SHAPE.OVAL)
    label_in(m, str(i + 1), size=12, font=HEAD, color="111111", align=PP_ALIGN.CENTER, margin=0)
    t_ = txt(s, f"mt{i}", 9.95, 1.65 + i * 0.62, 2.8, 0.55, [(f"{i + 1}  ", {"font": NUM, "color": AMBER}), (t, {})],
             size=12)
    anim(n, nm, "zoom", "click", dur=0.3)
    anim(n, nm, "grow", "after", dur=0.3, scale=140, reverse=True)
    anim(n, f"mt{i}", "fade", "with", dur=0.3)
zp = pic(s, "zoompanel", "panel_results.png", 5.75, 1.62, h=5.0, border=AMBER)
anim(n, "zoompanel", "fadedzoom", "click", dur=0.5)
txt(s, "uicap", 0.6, 6.75, 8, 0.3, "Genuine screenshot · run 8a5abdab583b · Imagery © Esri, Maxar, Earthstar Geographics",
    size=10, color=MUTED)
chrome(s, n)
trans(n, 3895, 0.8)  # reveal
notes(s, """
WHAT TO SAY: A genuine screenshot after a run on the Tehri sub-basin. (1) choose a location and period;
(2) one RUN button; (3) flagged catchments drawn on their real HydroBASINS polygons; (4) the results panel —
48 analysed, 8 anomalous, 1 extreme, ranked with the main driver; (5) legend and data credits, including the run
id; (6) tabs for analysis, validation and reports.
CLICKS: numbered markers pop in one by one; the last click zooms into the real results panel.
TRANSITION: "Here is the journey a user takes."
""")

# =================================================================== 17 USER JOURNEY
s, n = new_slide()
header(s, n, "05 · Live demo", "User journey")
JR = [("menu_locations.png", "Pick a location", "sub-basins, districts or towns"),
      ("map_aoi.png", "Area is outlined", "Tehri: 7,367 km² · 48 catchments"),
      ("running_log.png", "RUN shows real stages", "datasets → features → clustering → anomalies"),
      ("panel_results.png", "Ranked results", "8 anomalous · 1 extreme")]
for i, (img, t, d) in enumerate(JR):
    x = 0.6 + i * 3.1
    fr = box(s, f"jf{i}", x, 1.65, 2.8, 4.7, fill=PANEL, radius=0.05)
    from PIL import Image as PImg
    iw, ih = PImg.open(A / img).size
    bw, bh = 2.56, 3.3
    r_img, r_box = iw / ih, bw / bh
    crop = (0, 0, 0, 1 - r_img / r_box) if r_img < r_box else (0, 0, 1 - r_box / r_img, 0)
    pic(s, f"ji{i}", img, x + 0.12, 1.77, w=bw, h=bh, crop=crop, border=None)
    txt(s, f"jt{i}", x + 0.15, 5.2, 2.5, 1.0, [[(f"{i + 1}  ", {"font": NUM, "color": TEAL, "size": 18}),
        (t, {"font": HEAD, "size": 15})], [(d, {"size": 12, "color": MUTED})]])
    for nm in ("jf", "ji", "jt"):
        anim(n, f"{nm}{i}", "fly" if nm == "jf" else "fade", "click" if nm == "jf" else "with", dir=11, dur=0.45)
    if i < 3:
        arrow(s, f"ja{i}", x + 2.82, 4.0, x + 3.08, 4.0, color=TEAL, w=2.5)
        anim(n, f"ja{i}", "wipe", "after", dir=4, dur=0.3)
chrome(s, n)
trans(n, 3855, 0.8)
notes(s, """
WHAT TO SAY: Four steps, all genuine screenshots. Pick a location from the list; the area is outlined (Tehri,
7,367 km², 48 catchments); press RUN and watch the real pipeline stages (in this run: CHIRPS 20/20 years ready, 322
hill catchments retained of 386, 32 features after pruning); then read the ranked results.
TRANSITION: "Let's look at what that run produced."
""")

# =================================================================== 18 DEMO (video)
s, n = new_slide()
header(s, n, "05 · Live demo", "A real run: Tehri sub-basin, 2001–2020")
slot = box(s, "video_slot", 0.6, 1.6, 7.2, 4.05, fill=PANEL2, radius=0.03)
txt(s, "vidcap", 0.6, 5.72, 7.2, 0.6, "Walk-through video assembled from genuine app screenshots of this run (no "
    "simulated UI). Plays when the slide opens.", size=11, color=MUTED)
IO = [("INPUT", "Sub-basin 4524680 (Tehri) · 7,367 km² · 48 catchments · period 2001–2020", SKY),
      ("PROCESSING", "Model fitted on all 322 Uttarakhand hill catchments; peers and percentiles are state-wide", TEAL),
      ("OUTPUT", "8 anomalous catchments: 4 unusual · 3 high · 1 extreme", AMBER),
      ("RESULT", "Top flag 4120725690: monsoon soil moisture 0.22 vs peer median 0.39. Built-up land 19.05 km² "
       "(WorldCover, exposure context only)", RED)]
for i, (k, d, c) in enumerate(IO):
    b = box(s, f"io{i}", 8.15, 1.6 + i * 1.18, 4.55, 1.04, fill=PANEL, radius=0.12)
    label_in(b, [[(k, {"font": HEAD, "size": 12, "color": c})], [(d, {"size": 12})]], margin=0.2)
    anim(n, f"io{i}", "fly", "click", dir=2, dur=0.45)
    if i < 3:
        arrow(s, f"ioa{i}", 10.4, 1.6 + i * 1.18 + 1.04, 10.4, 1.6 + (i + 1) * 1.18, color=c, w=1.75)
        anim(n, f"ioa{i}", "wipe", "after", dir=1, dur=0.25)
SPEC["video"] = {"slide": n, "slot": "video_slot"}
chrome(s, n)
trans(n, 1793, 0.8)
notes(s, """
WHAT TO SAY: This is a real run. Input: the Tehri sub-basin, 48 catchments, 2001–2020. Processing: the model is
fitted on all 322 Uttarakhand catchments so peers are regional. Output: 8 anomalous catchments — 4 unusual, 3 high,
1 extreme. The top catchment's strongest driver is low monsoon soil moisture. WorldCover marks 19.05 km² as
built-up inside the area — shown as exposure context, not risk.
VIDEO: built only from screenshots of the running app; it auto-plays.
TRANSITION: "Does any of this relate to real floods? Here are the results."
""")

# =================================================================== 19 RESULTS: groups vs baseline
s, n = new_slide()
header(s, n, "06 · Results", "Do the groups carry flood information beyond elevation?")
layered_chart(s, n, "chart_val", XL_CHART_TYPE.COLUMN_CLUSTERED,
              ["UK · Full", "UK · Rain+terrain", "UK · Rain response", "HP · Full", "HP · Rain+terrain", "HP · Rain response"],
              [("Discovered groups", (0.122, 0.182, 0.250, 0.000, 0.092, 0.089)),
               ("Elevation bands (same k)", (0.145, 0.145, 0.182, 0.318, 0.312, 0.312))],
              [AMBER, "5B6B7A"], 0.6, 1.95, 7.6, 4.4, size=11, gap=70, vmax=0.36, legend_y=1.6, label_size=10)
txt(s, "valcap", 0.6, 6.38, 7.6, 0.45, "ε² (Kruskal–Wallis effect size) of out-of-period flood counts, 2021–2023. "
    "UK = Uttarakhand (36 events), HP = Himachal Pradesh (101 events).", size=11, color=MUTED)
big = box(s, "win", 8.55, 1.6, 4.15, 2.3, fill=TEAL_D, alpha=0.4, line=TEAL, radius=0.08)
label_in(big, [[("0.25", {"font": NUM, "size": 48, "color": AMBER}), ("  vs  ", {"size": 16, "color": MUTED}),
                ("0.18", {"font": NUM, "size": 30, "color": GREY})],
               [("Uttarakhand rain-response groups separated later floods better than same-size elevation bands",
                 {"size": 13})]], margin=0.25)
anim(n, "win", "fadedzoom", "click", dur=0.5)
anim(n, "win", "grow", "after", dur=0.35, scale=105, reverse=True)
hon = box(s, "honest", 8.55, 4.1, 4.15, 2.25, fill=PANEL, line=RED, radius=0.08)
label_in(hon, [[("Where it did not work", {"font": HEAD, "size": 14, "color": RED})],
               [("In Himachal Pradesh elevation bands won every comparison. The clustering with the best silhouette "
                 "(0.455) carried almost no flood signal.", {"size": 12, "color": MUTED})]], margin=0.25)
anim(n, "honest", "fade", "click", dur=0.5)
txt(s, "eps", 8.55, 6.4, 4.15, 0.45, "ε² = 0: flood counts do not differ between groups", size=10, color=MUTED)
chrome(s, n)
trans(n, 1793, 0.8)
notes(s, """
WHAT TO SAY: The key test. For each grouping we ask how strongly flood counts in 2021–2023 — years the features
never saw — differ between groups (ε², from Kruskal–Wallis). We compare with elevation bands of the same size.
In Uttarakhand, rain-response groups reached 0.25 versus 0.18: they carried information beyond elevation.
In Himachal Pradesh, elevation bands won everywhere, and the HDBSCAN split with the best internal score carried
essentially no flood signal. Internal cluster quality is not the same as real-world relevance.
CLICKS: groups series, then baseline series, then the two take-aways.
TRANSITION: "What about the anomaly flags, and the data itself?"
""")

# =================================================================== 20 RESULTS: anomalies + CHIRPS
s, n = new_slide()
header(s, n, "06 · Results", "Anomaly flags, and a surprise in the rainfall data")
layered_chart(s, n, "chart_sev", XL_CHART_TYPE.BAR_STACKED, ["Uttarakhand", "Himachal Pradesh"],
              [("Unusual", (27, 31)), ("High", (13, 16)), ("Extreme", (4, 4))], [AMBER, RED, CRIMSON],
              0.6, 1.95, 5.9, 2.0, size=11, gap=45, fmt="0", pos=XL_LABEL_POSITION.CENTER, label_color="FFFFFF",
              fx="wipe", dir=4, legend_y=1.6)
txt(s, "sevcap", 0.6, 3.98, 5.9, 0.35, "Flagged catchments: 44 of 322 (Uttarakhand), 51 of 386 (Himachal Pradesh)",
    size=11, color=MUTED)
rr = box(s, "rr", 0.6, 4.45, 5.9, 1.95, fill=PANEL, radius=0.08)
label_in(rr, [[("1.15×", {"font": NUM, "size": 34, "color": AMBER}),
               ("  flood records per catchment-year for flagged catchments (Uttarakhand, p = 0.026)", {"size": 12})],
              [("Small and inconsistent: below 1 for flash floods within elevation bands, near 1 in Himachal. "
                "Anomaly flags are not a risk indicator.", {"size": 12, "color": MUTED})]], margin=0.25)
anim(n, "rr", "fade", "click", dur=0.5)
YRS = list(range(2001, 2021))
RAIN = [651.9, 753.9, 788.8, 760.1, 796.5, 778.0, 888.9, 806.6, 1210.3, 1452.9, 1808.8, 1463.2, 1803.2, 1256.4,
        1421.4, 1257.2, 1500.4, 1573.0, 1424.9, 1297.7]
layered_chart(s, n, "chart_chirps", XL_CHART_TYPE.COLUMN_STACKED, [str(y) for y in YRS],
              [("Before 2010", [v if y < 2010 else None for y, v in zip(YRS, RAIN)]),
               ("From 2010", [v if y >= 2010 else None for y, v in zip(YRS, RAIN)])],
              ["BF812D", "2B8CBE"], 6.85, 1.95, 5.85, 3.1, size=10, gap=35, fmt=None, show_value_axis=True,
              fx="wipe", dir=4, legend_y=1.6)
ck = box(s, "chirpsnote", 6.85, 5.15, 5.85, 1.25, fill=PANEL, line=AMBER, radius=0.08)
label_in(ck, [[("Pettitt change point 2010 · p = 0.0018 · +79%", {"font": HEAD, "size": 13, "color": AMBER})],
              [("Area-mean CHIRPS rain over Uttarakhand jumps from ≈ 826 to ≈ 1,478 mm/yr. More consistent with a "
                "product inhomogeneity than climate; data left unaltered and flagged in reports.", {"size": 11,
                                                                                                     "color": MUTED})]],
         margin=0.22)
anim(n, "chirpsnote", "fade", "after", dur=0.5)
chrome(s, n)
trans(n, 3853, 0.8)
notes(s, """
WHAT TO SAY: Left: Isolation Forest flagged 44 of 322 Uttarakhand catchments and 51 of 386 in Himachal. Flagged
catchments in Uttarakhand had about 15% more flood records per catchment-year (p = 0.026), but within elevation
bands the flash-flood ratio was below one, and Himachal was near one. So the flags are for investigation, not risk.
Right: a finding we did not expect. Annual CHIRPS rainfall over Uttarakhand steps up around 2009–2010 (Pettitt
change point 2010, p = 0.0018, +79%). That looks like a change in the product's inputs rather than the climate.
We did not alter the data; the reports flag it and users can compare 2001–2010 with 2011–2020.
TRANSITION: "So where is this useful?"
""")

# =================================================================== 21 APPLICATIONS
s, n = new_slide(image="bg_close.jpg")
header(s, n, "07 · Impact & next steps", "Where HillScope AI is useful")
APP = [("Field-survey prioritisation", "Rank catchments that differ from their peers for a closer look on the ground "
        "or in finer data."),
       ("Planning by analogy", "Find catchments that behave like a well-studied one and transfer what is known."),
       ("Data-quality auditing", "Automatic checks such as the CHIRPS change-point test catch problems in inputs."),
       ("Reproducible area reports", "A 5-page PDF for any area: map, anomalies, environment, history, methods "
        "and licences."),
       ("Teaching & research", "Open data, open methods and a transparent baseline make it a good teaching tool.")]
for i, (t, d) in enumerate(APP):
    x, y = (0.6 + (i % 3) * 4.1, 1.75 + (i // 3) * 2.45)
    if i >= 3:
        x += 2.05
    b = box(s, f"app{i}", x, y, 3.85, 2.2, fill=PANEL, alpha=0.9, radius=0.08)
    label_in(b, [[(t, {"font": HEAD, "size": 16})], [(d, {"size": 13, "color": MUTED})]], margin=0.28)
    anim(n, f"app{i}", "rise", "click" if i == 0 else "after", dur=0.45)
txt(s, "notwarn", 0.6, 6.55, 9, 0.35, "Not a flood forecast or early-warning system.", size=12, color=AMBER)
anim(n, "notwarn", "fade", "after", dur=0.4)
chrome(s, n)
trans(n, 3849, 0.9)
notes(s, """
WHAT TO SAY: Realistic uses: deciding which valleys to survey first; reasoning by analogy from well-studied
catchments; auditing input data; producing reproducible area reports; and teaching. It is a screening and
exploration aid — not a forecast and not an early-warning system.
TRANSITION: "We should be clear about its limits."
""")

# =================================================================== 22 LIMITATIONS
s, n = new_slide()
header(s, n, "07 · Impact & next steps", "Limitations we report openly")
LIM = [("Coarse flood records", "District-level matching credits almost every catchment with an event; effects are small."),
       ("No measured river flow", "Response features are estimates (Kirpich, Hack), not observations."),
       ("Rainfall inhomogeneity", "The CHIRPS step around 2009–2010 affects 20-year rainfall averages."),
       ("Coarse reanalysis", "ERA5 at 0.25° cannot resolve cloudburst cells."),
       ("Judgement in selection", "Score weights were fixed in advance; other weights would pick other models."),
       ("Exposure is not risk", "WorldCover built-up land shows where people live, not which buildings are at risk.")]
for i, (t, d) in enumerate(LIM):
    x, y = 0.6 + (i % 2) * 6.15, 1.7 + (i // 2) * 1.6
    b = box(s, f"lim{i}", x, y, 5.95, 1.4, fill=PANEL, radius=0.1)
    label_in(b, [[("⚠  ", {"color": AMBER, "size": 16}), (t, {"font": HEAD, "size": 16})],
                 [(d, {"size": 13, "color": MUTED})]], margin=0.28)
    anim(n, f"lim{i}", "wipe", "click" if i % 2 == 0 else "with", dir=4, dur=0.5)
chrome(s, n)
trans(n, 2817, 0.8)
notes(s, """
WHAT TO SAY: Six limitations. Flood records are district-level, so effects are small. There is no measured flow,
so response features are rough estimates. The CHIRPS step affects rainfall averages. ERA5 is too coarse for
cloudbursts. The model-selection weights are a judgement call. And built-up land is exposure, not risk.
TRANSITION: "These limits point directly to the next steps."
""")

# =================================================================== 23 FUTURE
s, n = new_slide()
header(s, n, "07 · Impact & next steps", "Roadmap")
tl = box(s, "tline", 0.9, 3.55, 11.5, 0.06, fill=TEAL, shape=MSO_SHAPE.RECTANGLE)
anim(n, "tline", "wipe", "click", dir=4, dur=1.0)
FUT = [("Catchment-level event inventory", "even a few hundred located events would sharpen validation"),
       ("Gauged discharge for test basins", "to test the response proxies against measured flow"),
       ("Second rainfall product", "cross-check the CHIRPS step change"),
       ("Uncertainty & scale", "multi-seed runs, PostGIS storage, more Himalayan states")]
for i, (t, d) in enumerate(FUT):
    cx = 1.6 + i * 3.25
    nd = box(s, f"fn{i}", cx - 0.2, 3.38, 0.4, 0.4, fill=BG, line=TEAL, lw=2.5, shape=MSO_SHAPE.OVAL)
    up = i % 2 == 0
    t_ = txt(s, f"ftx{i}", cx - 1.45, 1.75 if up else 4.15, 2.9, 1.5, [[(t, {"font": HEAD, "size": 16})],
             [(d, {"size": 13, "color": MUTED})]], align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.BOTTOM if up else MSO_ANCHOR.TOP)
    anim(n, f"fn{i}", "zoom", "after", delay=0.1, dur=0.3)
    anim(n, f"ftx{i}", "fly", "with", dir=10 if up else 11, dur=0.45)
txt(s, "proposed", 0.6, 6.5, 9, 0.35, "Proposed future work — not yet implemented.", size=12, color=MUTED)
anim(n, "proposed", "fade", "after", dur=0.4)
chrome(s, n)
trans(n, 3853, 0.8)
notes(s, """
WHAT TO SAY: The roadmap follows from the limits: a catchment-level event inventory; gauged discharge for a few
test basins; a second rainfall product to check the CHIRPS step; and uncertainty from multiple seeds, plus PostGIS
and more states. All of this is proposed, not done.
TRANSITION: "To wrap up."
""")

# =================================================================== 24 CONCLUSION
s, n = new_slide()
header(s, n, "Conclusion", "What to remember")
core = box(s, "core", 5.17, 3.37, 3.0, 1.1, fill=TEAL_D, line=TEAL, lw=1.5, radius=0.5)
label_in(core, "HillScope AI", size=20, font=HEAD, align=PP_ALIGN.CENTER)
QU = [("Problem", "Fast floods in small, ungauged Himalayan valleys with district-level records.", 0.6, 1.65, 10),
      ("Solution", "Group catchments by behaviour; flag the ones unlike their peers; check history afterwards.", 7.33, 1.65, 13),
      ("Implementation", "Open data → 36 features → 5 clustering + 3 anomaly methods → FastAPI + React map + PDF.", 0.6, 4.95, 12),
      ("Impact", "Transparent screening; beat elevation bands where rain regime varies (UK); honest where it didn't (HP).", 7.33, 4.95, 14)]
for i, (t, d, x, y, dr) in enumerate(QU):
    b = box(s, f"q{i}", x, y, 5.4, 1.45, fill=PANEL, radius=0.1)
    label_in(b, [[(t, {"font": HEAD, "size": 16, "color": TEAL})], [(d, {"size": 13, "color": MUTED})]], margin=0.28)
    anim(n, f"q{i}", "fly", "click" if i == 0 else "after", dir=dr, dur=0.55)
anim(n, "core", "fadedzoom", "after", dur=0.6)
anim(n, "core", "grow", "after", dur=0.4, scale=108, reverse=True)
chrome(s, n)
trans(n, 3849, 1.0)
notes(s, """
WHAT TO SAY: Problem — fast floods in ungauged valleys with coarse records. Solution — similarity-based screening:
group, compare to peers, check afterwards. Implementation — open data to 36 features, five clustering and three
anomaly methods, served by FastAPI to a React map and PDF reports. Impact — where the rain regime varies, the
groups beat elevation bands; where it doesn't, we say so.
TRANSITION: "References are on the next slide; then questions."
""")

# =================================================================== 25 REFERENCES
s, n = new_slide()
header(s, n, "References", "Key sources (click to open DOI)")
REF = [("Lehner & Grill 2013 — HydroSHEDS / HydroBASINS, Hydrol. Process.", "10.1002/hyp.9740"),
       ("Funk et al. 2015 — CHIRPS, Sci. Data", "10.1038/sdata.2015.66"),
       ("Hersbach et al. 2020 — ERA5, Q. J. R. Meteorol. Soc.", "10.1002/qj.3803"),
       ("Muñoz-Sabater et al. 2021 — ERA5-Land, ESSD", "10.5194/essd-13-4349-2021"),
       ("Zanaga et al. 2022 — ESA WorldCover 10 m 2021 v200", "10.5281/zenodo.7254221"),
       ("Poggio et al. 2021 — SoilGrids 2.0, SOIL", "10.5194/soil-7-217-2021"),
       ("Saharia et al. 2021 — India Flood Inventory, Nat. Hazards", "10.1007/s11069-021-04698-6"),
       ("Liu, Ting & Zhou 2008 — Isolation Forest, IEEE ICDM", "10.1109/ICDM.2008.17"),
       ("Breunig et al. 2000 — LOF, ACM SIGMOD", "10.1145/342009.335388"),
       ("Campello et al. 2013 — HDBSCAN, PAKDD", "10.1007/978-3-642-37456-2_14"),
       ("Rousseeuw 1987 — Silhouettes, J. Comput. Appl. Math.", "10.1016/0377-0427(87)90125-7"),
       ("Pettitt 1979 — change-point test, Appl. Stat.", "10.2307/2346729"),
       ("Dimri et al. 2017 — Cloudbursts in Indian Himalayas, Earth-Sci. Rev.", "10.1016/j.earscirev.2017.03.006"),
       ("Wagener et al. 2007 — Catchment classification, Geogr. Compass", "10.1111/j.1749-8198.2007.00039.x")]
for i, (t, doi) in enumerate(REF):
    col, row = i // 7, i % 7
    tb = txt(s, f"ref{i}", 0.6 + col * 6.15, 1.65 + row * 0.66, 5.95, 0.6,
             [[(t, {"size": 12})], [("doi.org/" + doi, {"size": 10, "color": TEAL})]])
    LINKS.append((n, f"ref{i}", "https://doi.org/" + doi))
txt(s, "refnote", 0.6, 6.4, 12, 0.4, "Full reference list (31 entries) in the accompanying IEEE paper. Project "
    "results are from runs b9bdd9fc918f, ed22137caa40, 3e2027cad5dc and 8a5abdab583b.", size=11, color=MUTED)
anim(n, "ref0", "fade", "after", dur=0.4)
chrome(s, n)
trans(n, 1793, 0.7)
notes(s, """
WHAT TO SAY: Key data and method sources; every DOI is clickable in slideshow mode. All project numbers come from
stored runs of the application.
TRANSITION: "Thank you."
""")

# =================================================================== 26 THANK YOU
s, n = new_slide(image="cover.jpg", image_name="!!bg")
txt(s, "!!brand", 0.8, 2.3, 8, 1.2, "Thank you", size=60, font=HEAD)
txt(s, "q", 0.8, 3.5, 7, 0.7, "Questions and discussion", size=24, font=LIGHT, color=TEAL)
txt(s, "contact", 0.8, 4.5, 7, 1.0, [[("[Presenter name]  ·  [email@domain]", {})], [("Code: [repository URL]", {})]], size=14,
    color=MUTED)
back = box(s, "back_menu", 0.8, 5.75, 2.4, 0.5, fill=PANEL2, line=TEAL, radius=0.5)
label_in(back, "☰  Back to contents", size=13, color=TEXT, align=PP_ALIGN.CENTER, margin=0.05)
LINKS.append((n, "back_menu", 2))
anim(n, "q", "fade", "after", dur=0.6)
anim(n, "contact", "fade", "after", dur=0.5)
anim(n, "back_menu", "zoom", "after", dur=0.4)
trans(n, 3849, 1.2)  # Morph via finalize_morph.py
notes(s, """
WHAT TO SAY: Thank you. Happy to take questions — and happy to run the app live on another valley.
INTERACTIVE: "Back to contents" jumps to the contents slide.
""")

# ------------------------------------------------------------------ resolve links
for (sn, shape, tgt) in LINKS:
    sl = SLIDES[sn - 1]
    sh = next(x for x in sl.shapes if x.name == shape)
    if isinstance(tgt, int):
        sh.click_action.target_slide = SLIDES[tgt - 1]
    else:
        sh.click_action.hyperlink.address = tgt

out = BUILD / "hillscope_base.pptx"
prs.save(out)
(BUILD / "anim_spec.json").write_text(json.dumps(SPEC, indent=1), encoding="utf-8")
print("slides:", len(SLIDES), "anims:", len(SPEC["anims"]), "links:", len(LINKS), "->", out)
