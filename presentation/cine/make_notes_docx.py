"""HillScope_AI_Speaker_Notes.docx: one section per slide with a thumbnail and the speaker notes from the PPTX."""
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from pptx import Presentation

pptx_path, thumbs, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
prs = Presentation(pptx_path)
doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Inches(8.27), Inches(11.69)
for side in ("left_margin", "right_margin"):
    setattr(sec, side, Inches(0.9))
sec.top_margin = sec.bottom_margin = Inches(0.8)
st = doc.styles["Normal"]
st.font.name = "Calibri"
st.font.size = Pt(11)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
for lvl, size in (("Heading 1", 16), ("Title", 24)):
    s = doc.styles[lvl]
    s.font.name = "Calibri"
    s.font.size = Pt(size)
    s.font.color.rgb = RGBColor(0x0E, 0x5F, 0x63)
    s.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")

doc.add_paragraph("HillScope AI — Speaker Notes", style="Title")
p = doc.add_paragraph("Companion to HillScope_AI_Cinematic_Interactive.pptx · 26 slides · about 25–30 minutes plus questions. "
                      "Labels in the notes: SAY = what to say; CLICK = what each click reveals; INTERACTIVE = what can be "
                      "clicked in slideshow mode; UNDERSTAND / CLARIFY = the point the audience must take away; NEXT = transition.")
p.runs[0].font.color.rgb = RGBColor(0x55, 0x60, 0x6B)


def title_of(slide):
    for sh in slide.shapes:
        if sh.name in ("title", "question", "!!brand", "q") and sh.has_text_frame:
            return sh.text_frame.text.replace("\n", " ")
    for sh in slide.shapes:
        if sh.name == "kicker" and sh.has_text_frame:
            return sh.text_frame.text.title()
    return ""


for i, s in enumerate(prs.slides, 1):
    h = doc.add_heading(f"Slide {i} — {title_of(s)}", level=1)
    h.paragraph_format.keep_with_next = True
    img = thumbs / f"slide{i:02d}.jpg"
    if img.exists():
        ip = doc.add_paragraph()
        ip.alignment = WD_ALIGN_PARAGRAPH.LEFT
        ip.paragraph_format.keep_with_next = True
        ip.add_run().add_picture(str(img), width=Inches(3.4))
    notes = s.notes_slide.notes_text_frame.text if s.has_notes_slide else ""
    buf = []
    for line in notes.splitlines():
        line = line.strip()
        if not line:
            continue
        head = line.split(":", 1)[0]
        if head.isupper() and ":" in line and len(head) <= 14:
            if buf:
                buf[-1] = buf[-1]
            buf.append(line)
        elif buf:
            buf[-1] += " " + line
        else:
            buf.append(line)
    for b in buf:
        para = doc.add_paragraph()
        para.paragraph_format.space_after = Pt(4)
        if ":" in b and b.split(":", 1)[0].isupper():
            k, v = b.split(":", 1)
            r = para.add_run(k + ":")
            r.bold = True
            r.font.color.rgb = RGBColor(0x0E, 0x5F, 0x63)
            para.add_run(v)
        else:
            para.add_run(b)
doc.save(out)
print("notes docx:", out)
