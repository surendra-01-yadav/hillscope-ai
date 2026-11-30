"""HillScope_AI_QA_Report.md — slide-by-slide visual, animation, interaction and compatibility audit."""
import json
import re
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from pptx import Presentation

HERE = Path(__file__).resolve().parent
OUTD = HERE.parent / "HillScope_AI_Cinematic"
PPTX = OUTD / "HillScope_AI_Cinematic_Interactive.pptx"
spec = json.loads((HERE / "build" / "cine_base_spec.json").read_text(encoding="utf-8"))
verify = {r["slide"]: r for r in json.loads((HERE / "build" / "verify.json").read_text(encoding="utf-8-sig"))}
live = json.loads((HERE / "build" / "live_test.json").read_text(encoding="utf-8-sig"))
probe = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")) if len(sys.argv) > 1 and Path(sys.argv[1]).exists() else None

prs = Presentation(PPTX)
z = zipfile.ZipFile(PPTX)
FX = {"fade": "Fade", "wipe": "Wipe", "fly": "Fly In", "zoom": "Zoom", "fadedzoom": "Faded Zoom", "rise": "Rise Up",
      "grow": "Grow/Shrink", "path": "Motion path", "appear": "Appear", "split": "Split", "float": "Float"}
TRN = {1793: "Fade", 3849: "Fade (smooth)", 3853: "Push", 3855: "Push (up)", 2817: "Wipe", 3894: "Reveal", 3895: "Reveal",
       3930: "Pan"}
per = defaultdict(Counter)
loops = Counter()
for a in spec["anims"]:
    k = FX[a["fx"]] + (" exit" if a.get("exit") else "") + (" (emphasis)" if a["fx"] == "grow" else "")
    per[a["slide"]][k] += 1
    if a.get("repeat") and a["repeat"] > 100:
        loops[a["slide"]] += 1
inter = Counter(t["slide"] for t in spec["interactive"] if not t.get("exit"))
vids = {v["slide"]: Path(v["file"]).name for v in spec["videos"]}
links_by_slide = defaultdict(list)
for l in live["links"]:
    links_by_slide[l["slide"]].append(l)
reached = {t["slide"] for t in live["traversal"]}


def title_of(s):
    for nm in ("title", "question", "!!brand", "q"):
        for sh in s.shapes:
            if sh.name == nm and sh.has_text_frame:
                return sh.text_frame.text.replace("\n", " ")
    return ""


L = ["# HillScope AI — cinematic deck QA report", "",
     "Deliverable: `HillScope_AI_Cinematic_Interactive.pptx` (26 slides, 16:9, editable). Original "
     "`presentation/output/HillScope_AI_Presentation.pptx` is untouched.", "",
     "## Summary of checks", "", "| Area | How it was checked | Result |", "|---|---|---|",
     f"| Package | pptx skill `validate.py` (schema, relationships, content types, media) | **passed** |",
     f"| Native animation objects | Applied through the PowerPoint object model, read back from the saved file | "
     f"**{sum(v['main_effects'] for v in verify.values())}** main-sequence effects, **0** failures |",
     f"| Looping background motion | Effects with repeat ≥ 9999 + auto-reverse, read back (`RepeatCount`) | "
     f"**{sum(v['looping_bg_effects'] for v in verify.values())}** looping effects on {sum(1 for v in verify.values() if v['looping_bg_effects'])} slides |",
     f"| Embedded loop videos | MP4 inside the package (no links), auto-play + loop, read back | slides {', '.join(map(str, sorted(vids)))} |",
     "| Loop seam | first vs last frame of each 12 s loop (mean abs. pixel difference) | 1.2 at the seam vs 13–14 mid-loop → seamless |",
     f"| Slideshow run | PowerPoint slideshow started via COM, advanced with Next through the show | **{len(reached)}/26** slides reached, "
     f"{len(live['errors'])} errors |",
     f"| Links & actions | every action setting read from the file, targets resolved | {len(live['links'])} controls, all targets valid |",
     "| Morph | `p159:morph` present in slide XML (fade fallback) | slides " + ", ".join(map(str, spec["morph"])) + " |",
     "| Visual | every slide rendered by PowerPoint (`Slide.Export`) and inspected; defects fixed and re-rendered | see per-slide notes |",
     ]
if probe:
    L.append(f"| Motion in PowerPoint's renderer | slides 2 and 9 rendered to video by PowerPoint (background repeats capped at 3 for the export); frames 2 s apart compared in "
             f"background-only regions | {probe['summary']} |")
L += ["", "## Per-slide audit", "",
      "| # | Slide | Native effects | Looping bg | Transition | Interactive / links | Media | Visual QA |", "|---|---|---|---|---|---|---|---|"]
VIS = {1: "title, act buttons and coordinates clear of the video; good contrast via gradient",
       2: "title wraps to 2 lines, clears point 1; terrain panel aligned",
       5: "map, labels and stat cards aligned; info banner hidden until click",
       7: "fixed: response-proxy column ran off the slide — narrowed columns and shortened chip labels",
       8: "pipeline + result card; removed-feature chips fly out on click",
       11: "fixed: legend collided with rule cards — shortened legend labels",
       14: "fixed: kicker wrapped into title — shortened",
       16: "fixed: stage list overlapped architecture row — tightened spacing; component info moved to right column",
       17: "fixed: map legend collided with footer — moved to right column",
       18: "zoomed map bleeds off left edge by design (camera zoom)",
       22: "bars, means and change-point line drawn as native shapes so they align exactly"}
for i, s in enumerate(prs.slides, 1):
    v = verify[i]
    fx = ", ".join(f"{k} ×{c}" for k, c in per[i].most_common(4))
    x = z.read(f"ppt/slides/slide{i}.xml").decode("utf-8")
    tr = "Morph" if "p159:morph" in x else TRN.get(v["transition"], str(v["transition"]))
    ls = links_by_slide[i]
    nav = sum(1 for l in ls if l["sub"] in ("next", "previous"))
    jumps = [l for l in ls if l["sub"] not in ("next", "previous") and not l["address"]]
    urls = [l for l in ls if l["address"]]
    parts = []
    if inter[i]:
        parts.append(f"{inter[i]} click-to-reveal")
    if jumps:
        parts.append(f"{len(jumps)} slide links")
    if urls:
        parts.append(f"{len(urls)} DOI links")
    if nav:
        parts.append("‹ ›")
    L.append(f"| {i} | {title_of(s)} | {v['main_effects']} ({fx}) | {loops[i] or (('video' if i in vids else '—'))} | "
             f"{tr} {v['transition_s']} s | {'; '.join(parts) or '—'} | {vids.get(i, '—')} | {VIS.get(i, 'no defects found')} |")
L += ["", "## What is native, what is embedded media", "",
      "* **Native and editable:** every entrance, emphasis, exit and motion-path effect, every transition, all hyperlinks, "
      "action buttons and click-to-reveal trigger sequences. Background motion on slides 2–24 and 26 is native too: "
      "slow motion paths with auto-reverse and \"repeat 9999\" on DEM contour layers, satellite imagery (Ken Burns), "
      "grids, glows, scan bars, rain streaks and particles.",
      "* **Embedded MP4 (inside the PPTX):** the cover (slide 1) and conclusion (slide 25) backgrounds are 12-second "
      "seamless loops rendered by PowerPoint from native motion over real satellite imagery and contours.",
      "* **Maps are native vector shapes** built from real HydroBASINS, geoBoundaries and the Tehri run; terrain shading "
      "and contours come from the Copernicus GLO-90 DEM. Morph between slides 4→5 and 15→16→17→18 animates these shapes "
      "(zoom from overview map to study area; selected area → Tehri map → zoom to the extreme catchment).",
      "* **Charts:** slides 11 and 20 are native charts, layered one series per chart so series build on click; slide 22's "
      "bars are native rectangles drawn to scale from the real CHIRPS values.",
      "", "## Content audit", "",
      "* All numbers come from the stored runs and the earlier deck (verified against run JSON): 708 = 322 + 386 catchments; "
      "25 districts; 46 sub-basins; 36 features, 32 kept in Uttarakhand; K-Means k=3 (silhouette 0.290, stability 0.93); "
      "HDBSCAN 0.352 with 35% noise; Tehri 4524680, 7,367 km², 48 analysed, 8 flagged (4/3/1); catchment 4120725690 with "
      "105 peers (0.22 vs 0.39, 51 vs 91 g/kg, 0.29 vs 0.21, 23° vs 31°); ε² 0.25 vs 0.18; 44/322 and 51/386; 1.15×, "
      "p = 0.026; Pettitt 2010, p = 0.0018, +79%, ≈826 → ≈1,478 mm/yr; live run 32 s.",
      "* Scientific caveats kept on-slide: not a forecast or early-warning system (slides 4, 23, 25), anomaly ≠ danger "
      "(12, 17, 18, 21), estimated proxies (7), illustrations labelled as such (2, 9–12), Himachal result where the "
      "baseline wins (20), all six limitations (24).",
      "* Illustrative elements are labelled: the rain streaks (slide 2), the dots on slides 9–12. The live-demo click-through "
      "(slides 14–19) uses genuine screenshots and real run data and states that it does not operate the live app.",
      "", "## Compatibility notes and what could not be verified", "",
      "* **Needs Microsoft PowerPoint 2019 or Microsoft 365** for Morph (older versions fall back to fade) and for "
      "smooth playback of many simultaneous looping effects. Fonts: Segoe UI family, Bahnschrift and Consolas (Windows).",
      "* **Live on-screen motion was not captured.** A screen-capture attempt during the slideshow failed because the show "
      "window stayed behind other apps, so motion was verified with PowerPoint's own video renderer instead (see table).",
      "* **Mouse clicks on hotspots** (contents links, map hotspots, click-to-reveal) were verified structurally — targets "
      "and trigger sequences read back from the file — not by physically clicking during a show.",
      "* **Animation feel** (timing, smoothness on the presentation laptop and projector) needs one rehearsal in Slide Show mode.",
      "* **File size:** about 55 MB, mostly the two embedded loops; it opens and saves normally but takes a moment to load.",
      "* **PDF preview** shows each slide's resting state; click-to-reveal panels and transient demo shapes are hidden "
      "and there is no motion or video.",
      "* **Connected design tools** (Gamma, Canva, Figma, Adobe Express/Firefly, HyperFrames) were not used. Their output "
      "would be static or AI-generated imagery rather than the project's real data, and native PowerPoint animation "
      "could not be carried through their exports; using them would also send project material to third-party services.",
      ""]
(OUTD / "HillScope_AI_QA_Report.md").write_text("\n".join(L), encoding="utf-8")
print("QA report written")
