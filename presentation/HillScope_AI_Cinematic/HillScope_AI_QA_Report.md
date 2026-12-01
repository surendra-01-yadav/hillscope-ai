# HillScope AI — cinematic deck QA report

Deliverable: `HillScope_AI_Cinematic_Interactive.pptx` (26 slides, 16:9, editable). Original `presentation/output/HillScope_AI_Presentation.pptx` is untouched.

## Summary of checks

| Area | How it was checked | Result |
|---|---|---|
| Package | pptx skill `validate.py` (schema, relationships, content types, media) | **passed** |
| Native animation objects | Applied through the PowerPoint object model, read back from the saved file | **619** main-sequence effects, **0** failures |
| Looping background motion | Effects with repeat ≥ 9999 + auto-reverse, read back (`RepeatCount`) | **129** looping effects on 23 slides |
| Embedded loop videos | MP4 inside the package (no links), auto-play + loop, read back | slides 1, 25 |
| Loop seam | first vs last frame of each 12 s loop (mean abs. pixel difference) | 1.2 at the seam vs 13–14 mid-loop → seamless |
| Slideshow run | PowerPoint slideshow started via COM, advanced with Next through the show | **26/26** slides reached, 0 errors |
| Links & actions | every action setting read from the file, targets resolved | 126 controls, all targets valid |
| Morph | `p159:morph` present in slide XML (fade fallback) | slides 5, 10, 11, 12, 13, 16, 17, 18 |
| Visual | every slide rendered by PowerPoint (`Slide.Export`) and inspected; defects fixed and re-rendered | see per-slide notes |
| Motion in PowerPoint's renderer | slides 2 and 9 rendered to video by PowerPoint (background repeats capped at 3 for the export); frames 2 s apart compared in background-only regions | motion confirmed in PowerPoint-rendered frames 2 s apart (no clicks pending): slide 2 whole-frame diff 6.06, background-only strip 5.96; slide 9 whole-frame 0.32, particle region 0.01, dot field 1.03 (0 = static) |

## Per-slide audit

| # | Slide | Native effects | Looping bg | Transition | Interactive / links | Media | Visual QA |
|---|---|---|---|---|---|---|---|
| 1 | HILLSCOPE AI | 11 (Fade ×4, Rise Up ×4, Wipe ×2) | video | Fade 1.2 s | 4 slide links | loop_himalaya.mp4 | title, act buttons and coordinates clear of the video; good contrast via gradient |
| 2 | Fast water, steep valleys, almost no measurements | 10 (Wipe ×4, Motion path ×3, Fade ×3) | 3 | Fade (smooth) 1.2 s | 2 slide links; ‹ › | — | title wraps to 2 lines, clears point 1; terrain panel aligned |
| 3 | Which catchments behave alike — and which behave unusually compared with their peers? | 35 (Motion path ×15, Fade ×12, Zoom ×7, Grow/Shrink (emphasis) ×1) | 14 | Push (up) 0.9 s | 2 slide links; ‹ › | — | no defects found |
| 4 | What HillScope AI does | 25 (Fade ×5, Rise Up ×5, Wipe ×5, Grow/Shrink (emphasis) ×5) | 3 | Reveal 1 s | 7 slide links; ‹ › | — | no defects found |
| 5 | Two Himalayan states, 708 hill catchments | 11 (Fade ×6, Fly In ×3, Motion path ×1, Wipe ×1) | 1 | Morph 1.3 s | 2 click-to-reveal; 2 slide links; ‹ › | — | map, labels and stat cards aligned; info banner hidden until click |
| 6 | Eight open datasets — and two are kept aside | 31 (Motion path ×9, Fly In ×9, Wipe ×8, Fade ×4) | 9 | Push 0.9 s | 9 click-to-reveal; 2 slide links; ‹ › | — | no defects found |
| 7 | 36 numbers that describe how a catchment might behave | 45 (Zoom ×36, Fade ×7, Motion path ×1, Wipe ×1) | 1 | Wipe 0.9 s | 2 slide links; ‹ › | — | fixed: response-proxy column ran off the slide — narrowed columns and shortened chip labels |
| 8 | Cleaning the numbers before any model sees them | 30 (Fade ×7, Zoom ×6, Motion path ×5, Wipe ×5) | 5 | Push 0.9 s | 6 click-to-reveal; 2 slide links; ‹ › | — | pipeline + result card; removed-feature chips fly out on click |
| 9 | How do you group things nobody has labelled? | 84 (Motion path ×44, Zoom ×33, Wipe ×4, Fade ×3) | 44 | Fade (smooth) 1 s | 2 slide links; ‹ › | — | no defects found |
| 10 | Five ways to find the groups | 15 (Fade ×6, Fly In ×5, Motion path ×4) | 1 | Morph 1.4 s | 5 click-to-reveal; 2 slide links; ‹ › | — | no defects found |
| 11 | Five answers. Which one do we trust? | 12 (Fade ×3, Fly In ×3, Motion path ×2, Wipe ×2) | 2 | Morph 1.2 s | 5 click-to-reveal; 2 slide links; ‹ › | — | fixed: legend collided with rule cards — shortened legend labels |
| 12 | Who doesn't fit their group? | 22 (Motion path ×9, Wipe ×6, Fade ×4, Grow/Shrink (emphasis) ×2) | 9 | Morph 1.2 s | 2 slide links; ‹ › | — | no defects found |
| 13 | Catchment 4120725690 against its 105 peers | 32 (Fade ×27, Motion path ×4, Faded Zoom ×1) | 1 | Morph 1.2 s | 2 slide links; ‹ › | — | no defects found |
| 14 | A map-first geospatial workspace | 23 (Fade ×9, Grow/Shrink (emphasis) ×6, Zoom ×6, Motion path ×1) | 2 | Fade (smooth) 1 s | 4 slide links; ‹ › | — | fixed: kicker wrapped into title — shortened |
| 15 | Four ways to choose where to look | 21 (Fade ×8, Fly In ×4, Fade exit ×3, Wipe ×2) | 1 | Pan 1 s | 3 slide links; ‹ › | — | no defects found |
| 16 | One button. Real stages, reported live. | 16 (Fade ×5, Rise Up ×5, Wipe ×4, Motion path ×2) | 2 | Morph 1.1 s | 23 click-to-reveal; 3 slide links; ‹ › | — | fixed: stage list overlapped architecture row — tightened spacing; component info moved to right column |
| 17 | Tehri sub-basin, 2001–2020 | 18 (Fade ×11, Zoom ×4, Motion path ×1, Wipe ×1) | 2 | Morph 1.4 s | 1 click-to-reveal; 4 slide links; ‹ › | — | fixed: map legend collided with footer — moved to right column |
| 18 | Why it stands out | 9 (Fade ×4, Wipe ×3, Zoom ×1, Fly In ×1) | — | Morph 1.5 s | 1 click-to-reveal; 3 slide links; ‹ › | — | zoomed map bleeds off left edge by design (camera zoom) |
| 19 | Five A4 pages, generated from the run | 29 (Motion path ×11, Fade ×7, Fly In ×5, Grow/Shrink (emphasis) ×5) | 11 | Reveal 1 s | 5 click-to-reveal; 2 slide links; ‹ › | — | no defects found |
| 20 | Do the groups know something elevation doesn't? | 11 (Fade ×4, Motion path ×2, Wipe ×2, Faded Zoom ×1) | 2 | Fade 1 s | 2 click-to-reveal; 2 slide links; ‹ › | — | no defects found |
| 21 | Are flagged catchments flooded more often? | 26 (Motion path ×11, Fade ×10, Wipe ×3, Faded Zoom ×1) | 11 | Push 0.9 s | 2 slide links; ‹ › | — | no defects found |
| 22 | The rainfall record jumps in 2010 | 52 (Wipe ×28, Fade ×19, Fly In ×3, Motion path ×2) | 2 | Wipe 1 s | 2 slide links; ‹ › | — | bars, means and change-point line drawn as native shapes so they align exactly |
| 23 | Where HillScope AI helps | 9 (Rise Up ×5, Fade ×3, Motion path ×1) | 1 | Fade (smooth) 1.1 s | 2 slide links; ‹ › | — | no defects found |
| 24 | What limits it — and what would fix it | 18 (Fly In ×12, Fade ×4, Motion path ×1, Wipe ×1) | 1 | Push 0.9 s | 2 slide links; ‹ › | — | no defects found |
| 25 |  | 6 (Wipe ×3, Fade ×2) | video | Fade 1.5 s | 2 slide links; ‹ › | loop_tehri.mp4 | no defects found |
| 26 | Questions? | 18 (Fade ×16, Motion path ×1, Faded Zoom ×1) | 1 | Fade (smooth) 1.2 s | 2 slide links; 12 DOI links | — | no defects found |

## What is native, what is embedded media

* **Native and editable:** every entrance, emphasis, exit and motion-path effect, every transition, all hyperlinks, action buttons and click-to-reveal trigger sequences. Background motion on slides 2–24 and 26 is native too: slow motion paths with auto-reverse and "repeat 9999" on DEM contour layers, satellite imagery (Ken Burns), grids, glows, scan bars, rain streaks and particles.
* **Embedded MP4 (inside the PPTX):** the cover (slide 1) and conclusion (slide 25) backgrounds are 12-second seamless loops rendered by PowerPoint from native motion over real satellite imagery and contours.
* **Maps are native vector shapes** built from real HydroBASINS, geoBoundaries and the Tehri run; terrain shading and contours come from the Copernicus GLO-90 DEM. Morph between slides 4→5 and 15→16→17→18 animates these shapes (zoom from overview map to study area; selected area → Tehri map → zoom to the extreme catchment).
* **Charts:** slides 11 and 20 are native charts, layered one series per chart so series build on click; slide 22's bars are native rectangles drawn to scale from the real CHIRPS values.

## Content audit

* All numbers come from the stored runs and the earlier deck (verified against run JSON): 708 = 322 + 386 catchments; 25 districts; 46 sub-basins; 36 features, 32 kept in Uttarakhand; K-Means k=3 (silhouette 0.290, stability 0.93); HDBSCAN 0.352 with 35% noise; Tehri 4524680, 7,367 km², 48 analysed, 8 flagged (4/3/1); catchment 4120725690 with 105 peers (0.22 vs 0.39, 51 vs 91 g/kg, 0.29 vs 0.21, 23° vs 31°); ε² 0.25 vs 0.18; 44/322 and 51/386; 1.15×, p = 0.026; Pettitt 2010, p = 0.0018, +79%, ≈826 → ≈1,478 mm/yr; live run 32 s.
* Scientific caveats kept on-slide: not a forecast or early-warning system (slides 4, 23, 25), anomaly ≠ danger (12, 17, 18, 21), estimated proxies (7), illustrations labelled as such (2, 9–12), Himachal result where the baseline wins (20), all six limitations (24).
* Illustrative elements are labelled: the rain streaks (slide 2), the dots on slides 9–12. The live-demo click-through (slides 14–19) uses genuine screenshots and real run data and states that it does not operate the live app.

## Compatibility notes and what could not be verified

* **Needs Microsoft PowerPoint 2019 or Microsoft 365** for Morph (older versions fall back to fade) and for smooth playback of many simultaneous looping effects. Fonts: Segoe UI family, Bahnschrift and Consolas (Windows).
* **Live on-screen motion was not captured.** A screen-capture attempt during the slideshow failed because the show window stayed behind other apps, so motion was verified with PowerPoint's own video renderer instead (see table).
* **Mouse clicks on hotspots** (contents links, map hotspots, click-to-reveal) were verified structurally — targets and trigger sequences read back from the file — not by physically clicking during a show.
* **Animation feel** (timing, smoothness on the presentation laptop and projector) needs one rehearsal in Slide Show mode.
* **File size:** about 55 MB, mostly the two embedded loops; it opens and saves normally but takes a moment to load.
* **PDF preview** shows each slide's resting state; click-to-reveal panels and transient demo shapes are hidden and there is no motion or video.
* **Connected design tools** (Gamma, Canva, Figma, Adobe Express/Firefly, HyperFrames) were not used. Their output would be static or AI-generated imagery rather than the project's real data, and native PowerPoint animation could not be carried through their exports; using them would also send project material to third-party services.
