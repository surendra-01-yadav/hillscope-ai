"""Toolkit for the cinematic HillScope deck: native shapes, real-geometry maps, motion backgrounds and an
animation spec that apply_cine.ps1 turns into native PowerPoint timing through COM."""
import json
import math
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

HERE = Path(__file__).resolve().parent
PRES = HERE.parent
A = PRES / "assets" / "processed"
G = PRES / "assets" / "geo"
M = HERE / "assets"
GEO = json.loads((G / "geo.json").read_text(encoding="utf-8"))

# ------------------------------------------------------------------ design tokens
BG = "070B12"
NAVY = "0B1322"
PANEL = "0F1A2A"
PANEL2 = "142236"
LINE = "22324A"
TEXT = "EAF2F8"
MUTED = "8FA3B8"
DIM = "5D6F84"
CYAN = "38D6F5"
TEAL = "2DD4BF"
TEAL_D = "0E5F63"
BLUE = "3B82F6"
AMBER = "F5A623"
RED = "E8412C"
CRIMSON = "B3121F"
VIOLET = "A78BFA"
LIME = "8BD450"
HEAD = "Segoe UI Semibold"
BODY = "Segoe UI"
LIGHT = "Segoe UI Light"
NUM = "Bahnschrift"
MONO = "Consolas"
SEV = {"unusual": AMBER, "high": RED, "extreme": CRIMSON, "normal": "2B3E55"}

W, H = 13.333, 7.5


class Deck:
    def __init__(self):
        self.prs = Presentation()
        self.prs.slide_width, self.prs.slide_height = Inches(W), Inches(H)
        self.slides = []
        self.spec = {"anims": [], "transitions": {}, "actions": [], "interactive": [], "videos": [], "morph": []}
        self.links = []

    # ------------------------------------------------------------- slides
    def slide(self, bg=BG):
        s = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        s.background.fill.solid()
        s.background.fill.fore_color.rgb = rgb(bg)
        self.slides.append(s)
        return s, len(self.slides)

    def notes(self, s, text):
        s.notes_slide.notes_text_frame.text = text.strip()

    def trans(self, n, effect, dur=0.9, morph=False):
        self.spec["transitions"][str(n)] = {"effect": effect, "dur": dur}
        if morph:
            self.spec["morph"].append(n)

    def link(self, n, shape, target):
        self.links.append((n, shape, target))

    # ------------------------------------------------------------- animation spec
    def anim(self, n, shape, fx="fade", trig="click", delay=0.0, dur=0.5, dir=None, path=None, exit=False,
             scale=None, reverse=False, repeat=None, bg=False):
        self.spec["anims"].append({"slide": n, "shape": shape, "fx": fx, "trig": trig, "delay": delay, "dur": dur,
                                   "dir": dir, "path": path, "exit": exit, "scale": scale, "reverse": reverse,
                                   "repeat": repeat, "bg": bg})

    def toggle(self, n, target, trigger, fx="fade", hide_on_self=True):
        self.spec["interactive"].append({"slide": n, "shape": target, "trigger": trigger, "fx": fx})
        if hide_on_self:
            self.spec["interactive"].append({"slide": n, "shape": target, "trigger": target, "fx": "fade", "exit": True})

    def finish(self, out):
        for (sn, shape, tgt) in self.links:
            sl = self.slides[sn - 1]
            sh = find(sl, shape)
            if isinstance(tgt, int):
                sh.click_action.target_slide = self.slides[tgt - 1]
            else:
                sh.click_action.hyperlink.address = tgt
        self.prs.save(out)
        (Path(out).parent / (Path(out).stem + "_spec.json")).write_text(json.dumps(self.spec, indent=1),
                                                                         encoding="utf-8")


def find(slide, name):
    def walk(shapes):
        for x in shapes:
            if x.name == name:
                return x
            if x.shape_type == 6:  # group
                r = walk(x.shapes)
                if r is not None:
                    return r
        return None
    r = walk(slide.shapes)
    if r is None:
        raise KeyError(name)
    return r


def rgb(h):
    return RGBColor.from_string(h)


def set_alpha(fill_elm_parent, alpha):
    sf = fill_elm_parent.find(qn("a:solidFill"))
    if sf is not None:
        a = etree.SubElement(sf[0], qn("a:alpha"))
        a.set("val", str(int(alpha * 100000)))


# ------------------------------------------------------------------ primitives
def txt(s, name, x, y, w, h, runs, size=16, color=TEXT, font=BODY, bold=False, align=PP_ALIGN.LEFT,
        anchor=MSO_ANCHOR.TOP, line=None, spacing=None, margin=0, char=None, wrap=True):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tb.name = name
    tf = tb.text_frame
    tf.word_wrap = wrap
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
            cs = o.get("char", char)
            if cs is not None:
                r._r.get_or_add_rPr().set("spc", str(int(cs * 100)))
    return tb


def box(s, name, x, y, w, h, fill=PANEL, line=None, radius=0.08, shape=MSO_SHAPE.ROUNDED_RECTANGLE, lw=1.0,
        alpha=None, line_alpha=None, group=None):
    shapes = group.shapes if group is not None else s.shapes
    sh = shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.name = name
    sh.shadow.inherit = False
    if fill:
        sh.fill.solid()
        sh.fill.fore_color.rgb = rgb(fill)
        if alpha is not None:
            set_alpha(sh.fill._xPr, alpha)
    else:
        sh.fill.background()
    if line:
        sh.line.color.rgb = rgb(line)
        sh.line.width = Pt(lw)
        if line_alpha is not None:
            set_alpha(sh.line._get_or_add_ln(), line_alpha)
    else:
        sh.line.fill.background()
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        sh.adjustments[0] = radius
    return sh


def label(sh, runs, size=14, color=TEXT, font=BODY, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.MIDDLE, margin=0.14,
          wrap=True):
    tf = sh.text_frame
    tf.word_wrap = wrap
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(margin)
    tf.margin_top = tf.margin_bottom = Inches(0.05)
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
            r.font.bold = o.get("bold", False)
            r.font.name = o.get("font", font)
            r.font.color.rgb = rgb(o.get("color", color))
    return sh


def pic(s, name, path, x, y, w=None, h=None, crop=None, rounded=False, border=None, lw=1.0, group=None):
    shapes = group.shapes if group is not None else s.shapes
    p = shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w) if w else None, Inches(h) if h else None)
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
        gd.set("fmla", "val 3000")
    if border:
        p.line.color.rgb = rgb(border)
        p.line.width = Pt(lw)
    return p


def fit_crop(path, bw, bh, anchor="center"):
    from PIL import Image
    iw, ih = Image.open(path).size
    ri, rb = iw / ih, bw / bh
    if ri > rb:  # too wide
        c = 1 - rb / ri
        return (c / 2, 0, c / 2, 0) if anchor == "center" else (0, 0, c, 0)
    c = 1 - ri / rb
    return (0, 0, 0, c) if anchor in ("top", "left") else (0, c / 2, 0, c / 2)


def line(s, name, x1, y1, x2, y2, color=TEAL, w=1.5, arrow=False, dash=None, alpha=None, group=None):
    shapes = group.shapes if group is not None else s.shapes
    c = shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.name = name
    c.line.color.rgb = rgb(color)
    c.line.width = Pt(w)
    ln = c.line._get_or_add_ln()
    if alpha is not None:
        set_alpha(ln, alpha)
    if dash:
        pd = etree.SubElement(ln, qn("a:prstDash"))
        pd.set("val", dash)
    if arrow:
        te = etree.SubElement(ln, qn("a:tailEnd"))
        te.set("type", "triangle")
        te.set("w", "med")
        te.set("len", "med")
    return c


def chip(s, name, x, y, text, color=TEXT, fill=PANEL2, line_c=LINE, size=12, h=0.36, w=None):
    w = w or (0.34 + 0.092 * len(text) * size / 12)
    b = box(s, name, x, y, w, h, fill=fill, line=line_c, radius=0.5)
    label(b, [(text, {"color": color})], size=size, align=PP_ALIGN.CENTER, margin=0.04, wrap=False)
    return w


# ------------------------------------------------------------------ chrome
def nav(d, s, n, home=1, overview=4):
    """‹  ⌂  ☰  ›  — previous, home (cover / act menu), overview, next."""
    for i, (nm, glyph, tip) in enumerate((("nav_prev", "‹", None), ("nav_home", "⌂", home), ("nav_menu", "☰", overview),
                                          ("nav_next", "›", None))):
        b = box(s, nm, 11.25 + i * 0.5, 6.98, 0.4, 0.36, fill=PANEL2, line=LINE, radius=0.35, alpha=0.9)
        label(b, glyph, size=13 if glyph in "‹›" else 11, color=MUTED, align=PP_ALIGN.CENTER, margin=0)
        if tip:
            d.link(n, nm, tip)
    d.spec["actions"] += [{"slide": n, "shape": "nav_prev", "action": 2}, {"slide": n, "shape": "nav_next", "action": 1}]


def footer(s, n, act):
    txt(s, "footer", 0.6, 7.03, 7, 0.3, [("HILLSCOPE AI", {"font": HEAD, "char": 2}), (f"   ·   {act}   ·   {n:02d}", {})],
        size=9, color=DIM)


def kicker(s, text, x=0.6, y=0.45, color=CYAN):
    return txt(s, "kicker", x, y, 9, 0.3, text.upper(), size=11, color=color, font=HEAD, char=3)


def title(s, text, x=0.6, y=0.72, w=12.1, size=32, color=TEXT, name="title"):
    return txt(s, name, x, y, w, 0.9, text, size=size, font=HEAD, color=color)


# ------------------------------------------------------------------ motion backgrounds (native, looping)
def bg_contours(d, s, n, img="contours_soft.png", alpha_box=None, drift=(0.03, 0.018), dur=16, x=-1.2, y=-0.9,
                w=15.8):
    p = pic(s, "bg_contours", G / img, x, y, w=w)
    d.anim(n, p.name, "path", "with", dur=dur, path=f"M 0 0 L {drift[0]} {drift[1]} E", reverse=True, repeat=9999,
           bg=True)
    return p


def bg_grid(d, s, n, dur=20):
    p = pic(s, "bg_grid", M / "grid.png", -0.6, -0.6, w=W + 1.2)
    d.anim(n, p.name, "path", "with", dur=dur, path="M 0 0 L 0.03 0.03 E", reverse=True, repeat=9999, bg=True)
    return p


def bg_glow(d, s, n, color="teal", x=8.5, y=-1.5, size=7.0, drift=(-0.12, 0.10), dur=14, name=None):
    p = pic(s, name or f"bg_glow_{color}", M / f"glow_{color}.png", x, y, w=size, h=size)
    d.anim(n, p.name, "path", "with", dur=dur, path=f"M 0 0 L {drift[0]} {drift[1]} E", reverse=True, repeat=9999,
           bg=True)
    return p


def bg_particles(d, s, n, count=14, area=(0.3, 0.6, 12.7, 6.4), color=CYAN, seed=3, rise=0.06, size=(0.03, 0.07),
                 alpha=(0.25, 0.7)):
    import random
    rnd = random.Random(seed)
    for i in range(count):
        sz = rnd.uniform(*size)
        x = rnd.uniform(area[0], area[0] + area[2])
        y = rnd.uniform(area[1], area[1] + area[3])
        dot = box(s, f"bg_pt{i}", x, y, sz, sz, fill=color, shape=MSO_SHAPE.OVAL, alpha=rnd.uniform(*alpha))
        dx = rnd.uniform(-0.02, 0.02)
        d.anim(n, dot.name, "path", "with", dur=rnd.uniform(6, 12), path=f"M 0 0 L {dx:.4f} {-rise * rnd.uniform(0.5, 1.2):.4f} E",
               reverse=True, repeat=9999, bg=True)


def bg_scan(d, s, n, dur=9, y=0, h=H):
    p = pic(s, "bg_scan", M / "scan.png", -1.0, y, w=1.0, h=h)
    d.anim(n, p.name, "path", "with", dur=dur, path="M 0 0 L 1.08 0 E", repeat=9999, bg=True)
    return p


def bg_kenburns(d, s, n, path, name="bg_sat", scale=1.16, drift=(-0.05, -0.035), dur=18, crop=None, darken=0.55,
                grad="grad_left.png"):
    w, h = W * scale, H * scale
    p = pic(s, name, path, -(w - W) / 2, -(h - H) / 2, w=w, h=h, crop=crop)
    d.anim(n, p.name, "path", "with", dur=dur, path=f"M 0 0 L {drift[0]} {drift[1]} E", reverse=True, repeat=9999,
           bg=True)
    if darken:
        ov = box(s, f"{name}_shade", 0, 0, W, H, fill=BG, alpha=darken, shape=MSO_SHAPE.RECTANGLE)
    if grad:
        pic(s, f"{name}_grad", M / grad, 0, 0, w=W, h=H)
    return p


def vignette(s):
    pic(s, "bg_vignette", M / "vignette.png", 0, 0, w=W, h=H)


# ------------------------------------------------------------------ maps from real geometry
class Proj:
    def __init__(self, bounds, x, y, w, h):
        lon0, lat0, lon1, lat1 = bounds
        self.k = math.cos(math.radians((lat0 + lat1) / 2))
        sx = w / ((lon1 - lon0) * self.k)
        sy = h / (lat1 - lat0)
        self.s = min(sx, sy)
        self.lon0, self.lat1 = lon0, lat1
        self.ox = x + (w - (lon1 - lon0) * self.k * self.s) / 2
        self.oy = y + (h - (lat1 - lat0) * self.s) / 2
        self.bounds = bounds

    def __call__(self, lon, lat):
        return self.ox + (lon - self.lon0) * self.k * self.s, self.oy + (self.lat1 - lat) * self.s

    def rect(self, b):
        x0, y0 = self(b[0], b[3])
        x1, y1 = self(b[2], b[1])
        return x0, y0, x1 - x0, y1 - y0


def freeform(shapes, name, rings, pj, fill=None, fill_alpha=None, line_c=TEAL, lw=0.5, line_alpha=None, closed=True):
    rings = [r for r in rings if len(r) > 2]
    if not rings:
        return None
    pts = [pj(*p) for p in rings[0]]
    fb = shapes.build_freeform(Inches(pts[0][0]), Inches(pts[0][1]), scale=1.0)
    fb.add_line_segments([(Inches(a), Inches(b)) for a, b in pts[1:]], close=closed)
    for r in rings[1:]:
        q = [pj(*p) for p in r]
        fb.move_to(Inches(q[0][0]), Inches(q[0][1]))
        fb.add_line_segments([(Inches(a), Inches(b)) for a, b in q[1:]], close=closed)
    sh = fb.convert_to_shape()
    sh.name = name
    sh.shadow.inherit = False
    if fill:
        sh.fill.solid()
        sh.fill.fore_color.rgb = rgb(fill)
        if fill_alpha is not None:
            set_alpha(sh.fill._xPr, fill_alpha)
    else:
        sh.fill.background()
    if line_c:
        sh.line.color.rgb = rgb(line_c)
        sh.line.width = Pt(lw)
        if line_alpha is not None:
            set_alpha(sh.line._get_or_add_ln(), line_alpha)
    else:
        sh.line.fill.background()
    return sh


def polyline(shapes, name, pts, pj, color=BLUE, lw=1.0, alpha=None):
    return freeform(shapes, name, [pts], pj, fill=None, line_c=color, lw=lw, line_alpha=alpha, closed=False)


def group(s, name):
    g = s.shapes.add_group_shape()
    g.name = name
    return g


def catchments_group(s, name, pj, regions=("uttarakhand", "himachal"), fill=None, line_c=TEAL, lw=0.35,
                     line_alpha=0.55, fill_alpha=0.18, colors=None):
    g = group(s, name)
    for rid in regions:
        for c in GEO["catchments"][rid]:
            col = (colors or {}).get(rid, fill)
            freeform(g.shapes, f"c{c['id']}", c["rings"], pj, fill=col, fill_alpha=fill_alpha if col else None,
                     line_c=line_c, lw=lw, line_alpha=line_alpha)
    return g


def states_group(s, name, pj, lw=1.6, color=TEXT, alpha=0.9):
    g = group(s, name)
    for rid in ("uttarakhand", "himachal"):
        freeform(g.shapes, f"st_{rid}", GEO["states"][rid], pj, line_c=color, lw=lw, line_alpha=alpha)
    return g


# ------------------------------------------------------------------ charts
def style_chart(ch, colors, size=11):
    ch.font.size = Pt(size)
    ch.font.color.rgb = rgb(MUTED)
    ch.font.name = BODY
    ch.has_legend = False
    va = ch.value_axis
    va.has_major_gridlines = True
    va.major_gridlines.format.line.color.rgb = rgb("1A273A")
    va.format.line.fill.background()
    va.tick_labels.font.color.rgb = rgb(MUTED)
    ca = ch.category_axis
    ca.format.line.color.rgb = rgb(LINE)
    ca.tick_labels.font.color.rgb = rgb(TEXT)
    for ser, c in zip(ch.plots[0].series, colors):
        ser.format.fill.solid()
        ser.format.fill.fore_color.rgb = rgb(c)
        ser.format.line.fill.background()


def layered_chart(d, s, n, name, ctype, cats, series, colors, x, y, w, h, size=11, gap=60, fmt="0.00",
                  pos=XL_LABEL_POSITION.OUTSIDE_END, label_color=TEXT, vmax=None, show_value_axis=False,
                  fx="wipe", dir=11, first="click", legend_y=None, label_size=None, trig_rest="click"):
    """One native chart per series stacked exactly; each layer shows one series, so series build in turn."""
    if legend_y is not None:
        lx = x + 0.1
        for k, (sname, _v) in enumerate(series):
            box(s, f"{name}_lg{k}", lx, legend_y + 0.08, 0.18, 0.18, fill=colors[k], radius=0.25)
            txt(s, f"{name}_lt{k}", lx + 0.26, legend_y, 3.4, 0.34, sname, size=12, color=TEXT)
            lx += 0.55 + 0.088 * len(sname)
    for k, _ in enumerate(series):
        cd = CategoryChartData()
        cd.categories = cats
        for sn_, vals in series:
            cd.add_series(sn_, vals)
        gf = s.shapes.add_chart(ctype, Inches(x), Inches(y), Inches(w), Inches(h), cd)
        gf.name = f"{name}_s{k}"
        ch = gf.chart
        style_chart(ch, colors, size=size)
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
            elif fmt is not None:
                dl = ser.data_labels
                dl.show_value = True
                dl.number_format = fmt
                dl.number_format_is_linked = False
                dl.position = pos
                dl.font.size = Pt(label_size or size)
                dl.font.color.rgb = rgb(label_color)
        d.anim(n, gf.name, fx, first if k == 0 else trig_rest, dir=dir, dur=0.7)
