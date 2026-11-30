"""Render paper/content.py to IEEEtran LaTeX, a two-column A4 PDF (ReportLab) and a two-column DOCX.

Run:  python paper/build_paper.py
"""
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

import content as C  # noqa: E402

HERE = Path(__file__).resolve().parent
FIG = HERE / "figures"
EQD = HERE / "build" / "eq"
EQD.mkdir(parents=True, exist_ok=True)
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"]

# ---------------------------------------------------------------- citation numbering (order of first use)
order: list[str] = []
CITE = re.compile(r"\[@([a-z0-9_,]+)\]")


def _scan(text):
    for m in CITE.finditer(text):
        for k in m.group(1).split(","):
            if k not in C.REFS:
                raise KeyError(k)
            if k not in order:
                order.append(k)


for b in C.BODY:
    if b[0] in ("p",):
        _scan(b[1])
    elif b[0] == "list":
        [_scan(t) for t in b[1]]
    elif b[0] == "fig":
        _scan(b[2])
    elif b[0] == "table":
        for r in b[4]:
            [_scan(c) for c in r]
missing = [k for k in C.REFS if k not in order]
assert not missing, f"uncited references: {missing}"


def num_cites(text, fmt):
    def rep(m):
        nums = sorted(order.index(k) + 1 for k in m.group(1).split(","))
        return fmt(nums)
    return CITE.sub(rep, text)


def plain_cite(nums):
    return "[" + "], [".join(map(str, nums)) + "]"


# ---------------------------------------------------------------- equations as images (PDF/DOCX)
EQS = []
plt.rcParams["mathtext.fontset"] = "stix"
for b in C.BODY:
    if b[0] == "eq":
        EQS.append(b)
        i = len(EQS)
        f = EQD / f"eq{i}.png"
        fig = plt.figure(figsize=(0.01, 0.01))
        fig.text(0, 0, "$" + b[1].replace(chr(92) + "frac", chr(92) + "dfrac") + "$", fontsize=10.5, family="STIXGeneral")
        plt.rcParams["mathtext.fontset"] = "stix"
        fig.savefig(f, dpi=600, bbox_inches="tight", pad_inches=0.02, transparent=True)
        plt.close(fig)

# =================================================================== LaTeX
TEXMAP = [("\\", r"\textbackslash{}"), ("&", r"\&"), ("%", r"\%"), ("#", r"\#"), ("_", r"\_")]
UNI = {"ε²": r"\ensuremath{\varepsilon^2}", "ε": r"\ensuremath{\varepsilon}", "ρ": r"\ensuremath{\rho}",
       "σ": r"\ensuremath{\sigma}", "≥": r"\ensuremath{\geq}", "≤": r"\ensuremath{\leq}", "±": r"\ensuremath{\pm}",
       "×": r"\ensuremath{\times}", "≈": r"\ensuremath{\approx}", "°": r"\ensuremath{^\circ}", "²": r"\ensuremath{^2}",
       "³": r"\ensuremath{^3}", "−": r"\ensuremath{-}", "–": "--", "—": "---", "·": r"\ensuremath{\cdot}",
       "\u201c": "``", "\u201d": "''", "<": r"\ensuremath{<}", ">": r"\ensuremath{>}", "|": r"\ensuremath{|}"}


def tex(s):
    s = num_cites(s, lambda n: r"\cite{" + ",".join(order[i - 1] for i in n) + "}")
    s = s.replace("<i>", "\x01i").replace("</i>", "\x02").replace("<b>", "\x01b").replace("</b>", "\x02")
    s = s.replace("<sub>", "\x01s").replace("</sub>", "\x02").replace("<sup>", "\x01p").replace("</sup>", "\x02")
    cites = re.findall(r"\\cite\{[^}]*\}", s)
    for j, c in enumerate(cites):
        s = s.replace(c, f"\x03{j}\x03", 1)
    for a, b in TEXMAP:
        s = s.replace(a, b)
    for a, b in UNI.items():
        s = s.replace(a, b)
    s = s.replace("\x01i", r"\textit{").replace("\x01b", r"\textbf{").replace("\x01s", r"\textsubscript{") \
         .replace("\x01p", r"\textsuperscript{").replace("\x02", "}")
    for j, c in enumerate(cites):
        s = s.replace(f"\x03{j}\x03", "~" + c)
    s = s.replace(" ~\\cite", "~\\cite")
    s = re.sub(r"Fig\. (\d)", r"Fig.~\1", s)
    return s


def build_tex():
    L = [r"\documentclass[conference,a4paper]{IEEEtran}",
         r"\IEEEoverridecommandlockouts",
         r"\usepackage[T1]{fontenc}", r"\usepackage[utf8]{inputenc}", r"\usepackage{cite}",
         r"\usepackage{amsmath,amssymb}", r"\usepackage{graphicx}", r"\usepackage{booktabs}",
         r"\usepackage{textcomp}", r"\usepackage{xcolor}", r"\usepackage[hidelinks]{hyperref}",
         r"\graphicspath{{figures/}}", "",
         r"\begin{document}", "", r"\title{" + tex(C.TITLE) + "}", "", r"\author{"]
    for i, (n, d, ins, city, em) in enumerate(C.AUTHORS):
        if i:
            L.append(r"\and")
        L.append(r"\IEEEauthorblockN{" + tex(n) + "}\n\\IEEEauthorblockA{\\textit{" + tex(d) + "} \\\\ \\textit{" +
                 tex(ins) + "} \\\\ " + tex(city) + " \\\\ " + r"\href{mailto:" + em + "}{" + tex(em) + "}}")
    L += ["}", "", r"\maketitle", "", r"\begin{abstract}", tex(C.ABSTRACT), r"\end{abstract}", "",
          r"\begin{IEEEkeywords}", tex(C.KEYWORDS), r"\end{IEEEkeywords}", ""]
    eqn = 0
    for b in C.BODY:
        k = b[0]
        if k == "h1":
            L += ["", r"\section{" + tex(b[1]) + "}"]
        elif k == "h2":
            L += [r"\subsection{" + tex(b[1]) + "}"]
        elif k == "p":
            L += [(r"\noindent " if L and L[-1] == r"\end{equation}" else "") + tex(b[1]), ""]
        elif k == "list":
            L += [r"\begin{enumerate}"] + [r"\item " + tex(t) for t in b[1]] + [r"\end{enumerate}"]
        elif k == "eq":
            eqn += 1
            L += [r"\begin{equation}", b[1].replace(r"\qquad", r"\qquad"), r"\label{" + b[2] + "}", r"\end{equation}"]
        elif k == "fig":
            f = b[1].replace(".png", ".pdf") if (FIG / b[1].replace(".png", ".pdf")).exists() else b[1]
            L += [r"\begin{figure}[!t]", r"\centering",
                  r"\includegraphics[width=0.95\columnwidth]{" + f + "}",
                  r"\caption{" + tex(b[2]) + "}", r"\label{" + b[3] + "}", r"\end{figure}", ""]
        elif k == "table":
            _, lab, cap, head, rows, frac, *note = b
            cols = "l" + "c" * (len(head) - 1)
            L += [r"\begin{table}[!t]", r"\caption{" + tex(cap) + "}", r"\label{" + lab + "}", r"\centering",
                  r"\footnotesize", r"\setlength{\tabcolsep}{3.2pt}",
                  r"\resizebox{\columnwidth}{!}{%" if len(head) > 5 else "",
                  r"\begin{tabular}{" + cols + "}", r"\toprule", " & ".join(tex(h) for h in head) + r" \\", r"\midrule"]
            for r in rows:
                if r[0].startswith("<b>") and not any(r[1:]):
                    L.append(r"\multicolumn{" + str(len(head)) + "}{l}{" + tex(r[0]) + r"} \\")
                else:
                    L.append(" & ".join(tex(c) for c in r) + r" \\")
            L += [r"\bottomrule", r"\end{tabular}" + ("}" if len(head) > 5 else "")]
            if note:
                L += [r"\\[2pt]", r"\parbox{\columnwidth}{\scriptsize " + tex(note[0]) + "}"]
            L += [r"\end{table}", ""]
    L += [r"\section*{Acknowledgment}", tex(C.ACK), "", r"\section*{Data and Code Availability}",
          tex(C.DATA_AVAIL).replace("https://github.com/surendra-01-yadav/hillscope-ai",
                                    r"\url{https://github.com/surendra-01-yadav/hillscope-ai}"), "",
          r"\begin{thebibliography}{" + str(len(order)) + "}"]
    for key in order:
        L.append(r"\bibitem{" + key + "} " + tex(C.REFS[key]).replace("https://", r"\url{https://").replace(
            "colorado.edu/ ", "colorado.edu/} "))
    L += [r"\end{thebibliography}", "", r"\end{document}", ""]
    (HERE / "hillscope_ieee.tex").write_text("\n".join(x for x in L if x is not None), encoding="utf-8")


# =================================================================== PDF (ReportLab)
def build_pdf():
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Frame, FrameBreak, Image, KeepTogether,
                                    NextPageTemplate, PageTemplate, Paragraph, Spacer, Table, TableStyle)

    fd = Path("C:/Windows/Fonts")
    for n, f in (("TNR", "times.ttf"), ("TNR-B", "timesbd.ttf"), ("TNR-I", "timesi.ttf"), ("TNR-BI", "timesbi.ttf")):
        pdfmetrics.registerFont(TTFont(n, str(fd / f)))
    pdfmetrics.registerFontFamily("TNR", normal="TNR", bold="TNR-B", italic="TNR-I", boldItalic="TNR-BI")

    W, H = A4
    LM = RM = 14.3 * mm
    TM, BM = 19 * mm, 22 * mm
    GAP = 4.2 * mm
    CW = (W - LM - RM - GAP) / 2
    TITLE_H = 64 * mm

    body = ParagraphStyle("b", fontName="TNR", fontSize=10, leading=11.6, alignment=TA_JUSTIFY, firstLineIndent=10,
                          spaceAfter=0)
    abst = ParagraphStyle("a", parent=body, fontName="TNR-B", fontSize=9, leading=10.4, firstLineIndent=10)
    h1 = ParagraphStyle("h1", fontName="TNR", fontSize=10, leading=12, alignment=TA_CENTER, spaceBefore=8,
                        spaceAfter=4)
    h2 = ParagraphStyle("h2", fontName="TNR-I", fontSize=10, leading=12, alignment=TA_LEFT, spaceBefore=5,
                        spaceAfter=2)
    cap = ParagraphStyle("c", fontName="TNR", fontSize=8, leading=9.4, alignment=TA_JUSTIFY)
    tcap = ParagraphStyle("tc", fontName="TNR", fontSize=8, leading=9.6, alignment=TA_CENTER)
    cell = ParagraphStyle("cell", fontName="TNR", fontSize=7.6, leading=8.8, alignment=TA_CENTER)
    cellL = ParagraphStyle("cellL", parent=cell, alignment=TA_LEFT)
    note = ParagraphStyle("n", fontName="TNR", fontSize=7, leading=8.2, alignment=TA_JUSTIFY)
    ref = ParagraphStyle("r", fontName="TNR", fontSize=8, leading=9.3, leftIndent=16, firstLineIndent=-16,
                         alignment=TA_LEFT, spaceAfter=1.2)
    title = ParagraphStyle("t", fontName="TNR", fontSize=20, leading=23, alignment=TA_CENTER)
    auth = ParagraphStyle("au", fontName="TNR", fontSize=10, leading=11.6, alignment=TA_CENTER)

    def rl(s):
        s = num_cites(s, plain_cite).replace("<sup>", '<super rise="3" size="6.5">').replace("<sub>", '<sub rise="1.5" size="7">').replace("</sup>", "</super>")
        return s.replace("&", "&amp;").replace("&amp;amp;", "&amp;")

    def sc(text):  # small-caps imitation for section headings
        out = []
        for w in text.split(" "):
            up = "".join(ch.upper() if ch.isascii() else ch for ch in w[1:])
            out.append(f"{w[0].upper()}<font size=8>{up}</font>" if w else w)
        return " ".join(out)

    story = [Paragraph(rl(C.TITLE), title), Spacer(1, 10)]
    acells = []
    for (n, d, ins, city, em) in C.AUTHORS:
        acells.append(Paragraph(f"{rl(n)}<br/><i>{rl(d)}</i><br/><i>{rl(ins)}</i><br/>{rl(city)}<br/>{rl(em)}", auth))
    at = Table([acells], colWidths=[(W - LM - RM) / len(acells)] * len(acells))
    at.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story += [at, FrameBreak(), NextPageTemplate("later")]
    story += [Paragraph("<b><i>Abstract</i>\u2014</b>" + rl(C.ABSTRACT), abst), Spacer(1, 4),
              Paragraph("<b><i>Index Terms</i>\u2014</b>" + rl(C.KEYWORDS), abst), Spacer(1, 2)]

    sec = sub = eqn = fign = tabn = 0
    for b in C.BODY:
        k = b[0]
        if k == "h1":
            sub = 0
            story += [CondPageBreak(40), Paragraph(f"{ROMAN[sec]}. {sc(b[1])}", h1)]
            sec += 1
        elif k == "h2":
            story += [CondPageBreak(30), Paragraph(f"{chr(65 + sub)}. {rl(b[1])}", h2)]
            sub += 1
        elif k == "p":
            after_eq = story and isinstance(story[-1], Table) and getattr(story[-1], "_iseq", False)
            story.append(Paragraph(rl(b[1]), ParagraphStyle("ni", parent=body, firstLineIndent=0) if after_eq else body))
        elif k == "list":
            for i, t in enumerate(b[1], 1):
                story.append(Paragraph(f"{i}) " + rl(t), ParagraphStyle("li", parent=body, firstLineIndent=0,
                                                                         leftIndent=14, bulletIndent=4)))
        elif k == "eq":
            eqn += 1
            from PIL import Image as PImg
            p = EQD / f"eq{eqn}.png"
            w, h = PImg.open(p).size
            iw = min(w / 600 * 72, CW - 30)
            ih = iw * h / w
            t = Table([[Image(str(p), iw, ih), Paragraph(f"({eqn})", ParagraphStyle("en", parent=body,
                                                                                        alignment=2, firstLineIndent=0))]],
                      colWidths=[CW - 22, 22])
            t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("ALIGN", (0, 0), (0, 0), "CENTER"),
                                   ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                                   ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
            t._iseq = True
            story.append(t)
        elif k == "fig":
            fign += 1
            from PIL import Image as PImg
            p = FIG / b[1]
            w, h = PImg.open(p).size
            iw = 0.95 * CW
            ih = iw * h / w
            kt = KeepTogether([Spacer(1, 5), Image(str(p), iw, ih), Spacer(1, 3),
                               Paragraph(f"Fig. {fign}. " + rl(b[2]), cap), Spacer(1, 6)])
            kt._isfloat = True
            story.append(kt)
        elif k == "table":
            tabn += 1
            _, lab, captxt, head, rows, frac, *nt = b
            data = [[Paragraph(f"<b>{rl(h)}</b>", cellL if i == 0 else cell) for i, h in enumerate(head)]]
            spans = []
            for ri, r in enumerate(rows, 1):
                if r[0].startswith("<b>") and not any(r[1:]):
                    spans.append(ri)
                data.append([Paragraph(rl(c), cellL if i == 0 else cell) for i, c in enumerate(r)])
            t = Table(data, colWidths=[f * CW for f in frac])
            st = [("LINEABOVE", (0, 0), (-1, 0), 0.8, colors.black), ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.black),
                  ("LINEBELOW", (0, -1), (-1, -1), 0.8, colors.black), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                  ("TOPPADDING", (0, 0), (-1, -1), 1.2), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.2),
                  ("LEFTPADDING", (0, 0), (-1, -1), 2), ("RIGHTPADDING", (0, 0), (-1, -1), 2)]
            for ri in spans:
                st.append(("SPAN", (0, ri), (-1, ri)))
            t.setStyle(TableStyle(st))
            blk = [Spacer(1, 5), Paragraph(f"TABLE {ROMAN[tabn - 1]}<br/>{sc(captxt)}", tcap), Spacer(1, 3), t]
            if nt:
                blk += [Spacer(1, 2), Paragraph(rl(nt[0]), note)]
            kt = KeepTogether(blk + [Spacer(1, 6)])
            kt._isfloat = True
            story.append(kt)
    story += [Paragraph(sc("Acknowledgment"), h1), Paragraph(rl(C.ACK), body),
              Paragraph(sc("Data and Code Availability"), h1), Paragraph(rl(C.DATA_AVAIL), body),
              Paragraph(sc("References"), h1)]
    for i, key in enumerate(order, 1):
        story.append(Paragraph(f"[{i}]&nbsp;&nbsp;" + rl(C.REFS[key]), ref))

    def footer(cv, doc):
        cv.saveState()
        cv.setFont("TNR", 8)
        cv.drawCentredString(W / 2, 11 * mm, str(doc.page))
        cv.restoreState()

    y0 = BM
    colh = H - TM - BM
    first = [Frame(LM, H - TM - TITLE_H, W - LM - RM, TITLE_H, id="title", leftPadding=0, rightPadding=0,
                   topPadding=0, bottomPadding=0),
             Frame(LM, y0, CW, colh - TITLE_H - 4 * mm, id="l1", leftPadding=0, rightPadding=0, topPadding=0,
                   bottomPadding=0),
             Frame(LM + CW + GAP, y0, CW, colh - TITLE_H - 4 * mm, id="r1", leftPadding=0, rightPadding=0,
                   topPadding=0, bottomPadding=0)]
    later = [Frame(LM, y0, CW, colh, id="l", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0),
             Frame(LM + CW + GAP, y0, CW, colh, id="r", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)]
    from reportlab.platypus.flowables import Flowable

    class Flush(Flowable):
        def wrap(self, *a):
            return (0, 0)

        def draw(self):
            pass

    class FloatDoc(BaseDocTemplate):
        """Figures/tables that do not fit the current column wait for the next column top (like LaTeX [!t])."""
        pending: list = []
        force = False

        def handle_flowable(self, flowables):
            f = flowables[0]
            fr = getattr(self, "frame", None)
            if fr is None:
                return super().handle_flowable(flowables)
            if self.pending and not getattr(f, "_isfloat", False) and not isinstance(f, Flush)                     and not getattr(fr, "_atTop", 0):
                _, h0 = self.pending[0].wrapOn(self.canv, fr._getAvailableWidth(), fr._y - fr._y1p)
                if h0 <= fr._y - fr._y1p:
                    flowables.insert(0, self.pending.pop(0))
                    self.force = True
                    return super().handle_flowable(flowables)
            if self.pending and (getattr(fr, "_atTop", 0) or isinstance(f, Flush)):
                flowables[0:0] = self.pending
                self.pending = []
                self.force = True
                f = flowables[0]
            if getattr(f, "_isfloat", False) and not self.force:
                avail = fr._y - fr._y1p
                _, h = f.wrapOn(self.canv, fr._getAvailableWidth(), avail)
                if self.pending or (h > avail and not getattr(fr, "_atTop", 0)):
                    self.pending.append(flowables.pop(0))
                    return
            if not getattr(f, "_isfloat", False):
                self.force = False
            super().handle_flowable(flowables)

    for key in ("ONCLUSION", "CKNOWLEDGMENT"):
        story.insert(next(i for i, x in enumerate(story) if isinstance(x, Paragraph) and key in x.text) - 1, Flush())
    doc = FloatDoc(str(HERE / "hillscope_ieee.pdf"), pagesize=A4, title=C.TITLE,
                          author="[Author Names]", subject="IEEE-style research paper")
    doc.addPageTemplates([PageTemplate("first", first, onPage=footer), PageTemplate("later", later, onPage=footer)])
    doc.build(story)
    return CW


# =================================================================== DOCX
def build_docx():
    from docx import Document
    from docx.enum.section import WD_SECTION
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Mm, Pt

    d = Document()
    st = d.styles["Normal"]
    st.font.name = "Times New Roman"
    st.font.size = Pt(10)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    pf = st.paragraph_format
    pf.space_after = Pt(0)
    pf.space_before = Pt(0)
    pf.line_spacing = 1.0
    s0 = d.sections[0]
    s0.page_width, s0.page_height = Mm(210), Mm(297)
    s0.left_margin = s0.right_margin = Mm(14.3)
    s0.top_margin, s0.bottom_margin = Mm(19), Mm(22)

    TAG = re.compile(r"(<i>|</i>|<b>|</b>|<sub>|</sub>|<sup>|</sup>)")

    def runs(par, text, size=None, bold=False, italic=False):
        text = num_cites(text, plain_cite)
        state = {"i": italic, "b": bold, "sub": False, "sup": False}
        for tok in TAG.split(text):
            if not tok:
                continue
            if TAG.fullmatch(tok):
                on = not tok.startswith("</")
                state[tok.strip("</>")] = on
                continue
            r = par.add_run(tok)
            r.italic, r.bold = state["i"], state["b"]
            r.font.subscript, r.font.superscript = state["sub"], state["sup"]
            if size:
                r.font.size = Pt(size)
        return par

    def para(text, size=10, align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent=True, bold=False, italic=False, after=0,
             before=0):
        p = d.add_paragraph()
        p.alignment = align
        if indent:
            p.paragraph_format.first_line_indent = Pt(10)
        p.paragraph_format.space_after = Pt(after)
        p.paragraph_format.space_before = Pt(before)
        return runs(p, text, size, bold, italic)

    def heading(text, level):
        if level == 1:
            p = para(text, 10, WD_ALIGN_PARAGRAPH.CENTER, False, before=8, after=4)
            for r in p.runs:
                r.font.small_caps = True
        else:
            para(text, 10, WD_ALIGN_PARAGRAPH.LEFT, False, italic=True, before=5, after=2)

    para(C.TITLE, 22, WD_ALIGN_PARAGRAPH.CENTER, False, after=10)
    t = d.add_table(rows=1, cols=len(C.AUTHORS))
    for c, (n, dep, ins, city, em) in zip(t.rows[0].cells, C.AUTHORS):
        c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        runs(c.paragraphs[0], f"{n}\n<i>{dep}</i>\n<i>{ins}</i>\n{city}\n{em}", 10)
    sec = d.add_section(WD_SECTION.CONTINUOUS)
    cols = sec._sectPr.xpath("./w:cols")
    ce = cols[0] if cols else OxmlElement("w:cols")
    ce.set(qn("w:num"), "2")
    ce.set(qn("w:space"), str(int(4.2 / 25.4 * 1440)))
    if not cols:
        sec._sectPr.append(ce)

    p = para("", 9, bold=True, after=4)
    runs(p, "<i>Abstract</i>\u2014" + C.ABSTRACT, 9, bold=True)
    p = para("", 9, bold=True, after=2)
    runs(p, "<i>Index Terms</i>\u2014" + C.KEYWORDS, 9, bold=True)

    secn = sub = eqn = fign = tabn = 0
    prev = None
    for b in C.BODY:
        k = b[0]
        last, prev = prev, k
        if k == "h1":
            heading(f"{ROMAN[secn]}. {b[1]}", 1)
            secn += 1
            sub = 0
        elif k == "h2":
            heading(f"{chr(65 + sub)}. {b[1]}", 2)
            sub += 1
        elif k == "p":
            para(b[1], indent=last != "eq")
        elif k == "list":
            for i, tx in enumerate(b[1], 1):
                p = para(f"{i}) " + tx, indent=False)
                p.paragraph_format.left_indent = Pt(14)
                p.paragraph_format.first_line_indent = Pt(-10)
        elif k == "eq":
            eqn += 1
            p = d.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(3)
            from PIL import Image as PImg
            w, h = PImg.open(EQD / f"eq{eqn}.png").size
            p.add_run().add_picture(str(EQD / f"eq{eqn}.png"), width=Mm(min(w / 600 * 25.4, 70)))
            p.add_run(f"\t({eqn})")
        elif k == "fig":
            fign += 1
            p = d.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(5)
            p.paragraph_format.keep_with_next = True
            p.add_run().add_picture(str(FIG / b[1]), width=Mm(0.95 * 88.6))
            para(f"Fig. {fign}. " + b[2], 8, indent=False, after=6)
        elif k == "table":
            tabn += 1
            _, lab, captxt, head, rows, frac, *nt = b
            p = para(f"TABLE {ROMAN[tabn - 1]}", 8, WD_ALIGN_PARAGRAPH.CENTER, False, before=5)
            p.paragraph_format.keep_with_next = True
            p = para(captxt, 8, WD_ALIGN_PARAGRAPH.CENTER, False, after=2)
            p.paragraph_format.keep_with_next = True
            for r in p.runs:
                r.font.small_caps = True
            tb = d.add_table(rows=1 + len(rows), cols=len(head))
            tb.alignment = WD_TABLE_ALIGNMENT.CENTER
            tb.style = "Table Grid"
            for j, h in enumerate(head):
                c = tb.rows[0].cells[j]
                runs(c.paragraphs[0], f"<b>{h}</b>", 7.5)
            for i, r in enumerate(rows, 1):
                if r[0].startswith("<b>") and not any(r[1:]):
                    m = tb.rows[i].cells[0].merge(tb.rows[i].cells[-1])
                    runs(m.paragraphs[0], r[0], 7.5)
                    continue
                for j, v in enumerate(r):
                    c = tb.rows[i].cells[j]
                    c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT if j == 0 else WD_ALIGN_PARAGRAPH.CENTER
                    runs(c.paragraphs[0], v, 7.5)
            for j, f in enumerate(frac):
                for row in tb.rows:
                    row.cells[j].width = Mm(f * 88.6)
            if nt:
                para(nt[0], 7, indent=False, before=2, after=6)
            else:
                para("", 4)
    heading("Acknowledgment", 1)
    para(C.ACK)
    heading("Data and Code Availability", 1)
    para(C.DATA_AVAIL)
    heading("References", 1)
    for i, key in enumerate(order, 1):
        p = para(f"[{i}]\t" + C.REFS[key], 8, WD_ALIGN_PARAGRAPH.LEFT, False, after=1)
        p.paragraph_format.left_indent = Pt(18)
        p.paragraph_format.first_line_indent = Pt(-18)
    d.save(HERE / "hillscope_ieee.docx")


def build_refs():
    L = ["References (IEEE style, numbered in order of first citation)", ""]
    for i, key in enumerate(order, 1):
        L.append(f"[{i}] " + re.sub(r"</?i>", "", C.REFS[key]))
    (HERE / "references.txt").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build_tex()
    build_pdf()
    build_docx()
    build_refs()
    import fitz
    doc = fitz.open(HERE / "hillscope_ieee.pdf")
    print("pages:", doc.page_count, "refs:", len(order))
