"""Write SPEAKER_NOTES.md and ANIMATION_INTERACTION_REPORT.md from the final PPTX and the verification data."""
import json
import re
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from pptx import Presentation

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
PPTX = OUT / "HillScope_AI_Presentation.pptx"
spec = json.loads((ROOT / "build" / "anim_spec.json").read_text(encoding="utf-8"))
verify = {r["slide"]: r for r in json.loads((ROOT / "build" / "verify.json").read_text(encoding="utf-8-sig"))}
show = json.loads((ROOT / "build" / "slideshow_test.json").read_text(encoding="utf-8-sig"))

prs = Presentation(PPTX)
titles = {}
notes_md = ["# HillScope AI — speaker notes", "",
            "Suggested length: about 25–30 minutes plus questions (≈ 1–1.5 min per slide).", ""]
for i, s in enumerate(prs.slides, 1):
    named = {sh.name: sh for sh in s.shapes if sh.has_text_frame}
    t = (named.get("title") or named.get("!!brand")).text_frame.text
    titles[i] = t.replace("\n", " ")
    notes = s.notes_slide.notes_text_frame.text if s.has_notes_slide else ""
    notes_md += [f"## Slide {i} — {titles[i]}", "", notes.strip(), ""]
(OUT / "SPEAKER_NOTES.md").write_text("\n".join(notes_md), encoding="utf-8")

# structural facts from the saved XML
z = zipfile.ZipFile(PPTX)
xml_stats = {}
for i in range(1, len(prs.slides) + 1):
    x = z.read(f"ppt/slides/slide{i}.xml").decode("utf-8")
    main = x.split('nodeType="mainSeq"')[1].split('nodeType="interactiveSeq"')[0] if 'nodeType="mainSeq"' in x else ""
    xml_stats[i] = {"click_steps": main.count('nodeType="clickEffect"'),
                    "morph": "p159:morph" in x,
                    "video": "<p:videoFile" in x or "p14:media" in x}

FXNAME = {"fade": "Fade", "wipe": "Wipe", "fly": "Fly In", "zoom": "Zoom", "fadedzoom": "Faded Zoom", "rise": "Rise Up",
          "grow": "Grow/Shrink (emphasis)", "path": "Motion path", "appear": "Appear"}
TRN = {1793: "Fade", 3849: "Fade (smooth)", 3853: "Push", 3855: "Push (up)", 2817: "Wipe", 3894: "Reveal",
       3895: "Reveal", 3930: "Pan"}
per = defaultdict(Counter)
for a in spec["anims"]:
    k = FXNAME[a["fx"]] + (" (exit)" if a.get("exit") else "")
    per[a["slide"]][k] += 1
inter = Counter(t["slide"] for t in spec["interactive"] if not t.get("exit"))

L = ["# HillScope AI — animation and interaction report", "",
     "File: `HillScope_AI_Presentation.pptx` (26 slides, 16:9, fully editable). Everything below is **native "
     "PowerPoint**: effects in the slide timing (`<p:timing>`), transitions, action settings and hyperlinks. "
     "Nothing relies on an HTML preview.", "",
     "## How it was verified", "",
     "| Check | Method | Result |", "|---|---|---|",
     "| Effects, transitions, nav buttons, hyperlinks, media | Read back from the saved file through the PowerPoint object model | see table |",
     "| Click steps per slide | Counted `clickEffect` nodes in each slide's main sequence (OOXML) | see table |",
     f"| Slideshow run | PowerPoint slideshow started via COM and advanced with Next through the whole show | "
     f"{len(show['slides'])} of 26 slides reached, {len(show['errors'])} errors |",
     "| Link targets | Read every action setting / hyperlink sub-address | contents → slides 3/6/9/12/16/19/21; ☰ → slide 2 on 25 slides; 14 DOI links |",
     "| Package | pptx skill `validate.py` (schema, relationships, content types) | all validations passed |",
     "| Visual | Every slide exported to PNG by PowerPoint and inspected | defects fixed (see below) |", "",
     "## Per-slide summary", "",
     "| # | Slide | Click steps | Native effects (count by type) | Transition | Interactive | Media |",
     "|---|---|---|---|---|---|---|"]
for i in range(1, len(prs.slides) + 1):
    v = verify[i]
    fx = ", ".join(f"{k} ×{c}" for k, c in per[i].most_common())
    tr = "Morph" if xml_stats[i]["morph"] else TRN.get(v["transition"], str(v["transition"]))
    ia = []
    if inter[i]:
        ia.append(f"{inter[i]} click-to-reveal triggers")
    if v["hyperlinks"] > 1:
        ia.append(f"{v['hyperlinks'] - 1} hyperlinks")
    if v["prev_next_buttons"]:
        ia.append("‹ ☰ › nav")
    elif i == 26:
        ia.append("back-to-contents link")
    L.append(f"| {i} | {titles[i]} | {xml_stats[i]['click_steps']} | {v['main_effects']}: {fx} | {tr} "
             f"({v['transition_s']} s) | {'; '.join(ia) or '—'} | {'MP4 video' if v['media'] else '—'} |")
L += ["", "## Highlights", "",
      "* **Cover (1):** automatic cinematic build — imagery fades in, title faded-zoom, tagline wipe, chips rise in sequence.",
      "* **Contents (2) and closing (26):** Morph transition; the cover image and title (`!!bg`, `!!brand`) glide into place. "
      "Each contents row is a hyperlink to its section.",
      "* **Architecture (10):** components and arrows build progressively; clicking any component in slideshow mode reveals a "
      "one-line explanation (interactive trigger sequence); clicking the banner hides it.",
      "* **Workflow (11) and data pipeline (12):** motion-path indicators travel along the flow while each stage pulses in turn.",
      "* **Peer comparison (15):** each red dot slides along a motion path from the peer median to the catchment's real value.",
      "* **Interface (16):** numbered markers pop in with emphasis, then a magnified inset of the real results panel.",
      "* **Charts (14, 19, 20):** native, editable charts. Each series is its own aligned chart layer, so series appear one click at a time.",
      "* **Demo (18):** embedded MP4 (20 s, 720p) built by PowerPoint from genuine app screenshots of the Tehri run; plays and loops when the slide opens.",
      "", "## Limitations and what could not be verified", "",
      "* **Morph** is written directly into the slide XML (`p159:morph`, fade fallback) because this machine's PowerPoint "
      "interop exposes no Morph constant. It needs PowerPoint 2019/365; older versions show the fade fallback.",
      "* **Chart builds:** PowerPoint's own *by series* chart build was refused through automation for these charts, so series "
      "reveal uses stacked chart layers. To edit a chart's numbers, change the same value in every layer (`chart_*_s0`, `_s1`, …).",
      "* **Visual timing:** the automated slideshow run confirms the show plays and advances. Animation smoothness and timing "
      "were not judged by eye in a live show. Rehearse once in Slide Show mode.",
      "* **Mouse clicks:** the click-to-reveal triggers on slide 10 and hyperlink clicks were verified structurally (targets read "
      "back from the file), not by physically clicking during a show.",
      "* **PDF:** the PDF shows each slide's final state. It has no animations, transitions, video playback or click-to-reveal "
      "behaviour; on slide 10 it shows the last explanation banner.",
      "* **Connected design tools** (Gamma, Canva, Figma, Adobe, HyperFrames) were not used to generate slides. Their exports "
      "would be static or would need re-building in PowerPoint to carry native animations, and would send project content to "
      "third-party services. All visuals are native PowerPoint shapes, genuine app screenshots and the project's own figures.",
      "* **Fonts:** Segoe UI, Segoe UI Light, Segoe UI Semibold and Bahnschrift ship with Windows. On macOS PowerPoint will substitute fonts.",
      ""]
(OUT / "ANIMATION_INTERACTION_REPORT.md").write_text("\n".join(L), encoding="utf-8")
print("notes + report written;", sum(x["click_steps"] for x in xml_stats.values()), "click steps total")
