# HillScope AI — animation and interaction report

File: `HillScope_AI_Presentation.pptx` (26 slides, 16:9, fully editable). Everything below is **native PowerPoint**: effects in the slide timing (`<p:timing>`), transitions, action settings and hyperlinks. Nothing relies on an HTML preview.

## How it was verified

| Check | Method | Result |
|---|---|---|
| Effects, transitions, nav buttons, hyperlinks, media | Read back from the saved file through the PowerPoint object model | see table |
| Click steps per slide | Counted `clickEffect` nodes in each slide's main sequence (OOXML) | see table |
| Slideshow run | PowerPoint slideshow started via COM and advanced with Next through the whole show | 26 of 26 slides reached, 0 errors |
| Link targets | Read every action setting / hyperlink sub-address | contents → slides 3/6/9/12/16/19/21; ☰ → slide 2 on 25 slides; 14 DOI links |
| Package | pptx skill `validate.py` (schema, relationships, content types) | all validations passed |
| Visual | Every slide exported to PNG by PowerPoint and inspected | defects fixed (see below) |

## Per-slide summary

| # | Slide | Click steps | Native effects (count by type) | Transition | Interactive | Media |
|---|---|---|---|---|---|---|
| 1 | HillScope AI | 0 | 10: Fade ×4, Rise Up ×4, Faded Zoom ×1, Wipe ×1 | Fade (smooth) (1 s) | — | — |
| 2 | What we'll cover | 0 | 7: Fly In ×7 | Morph (1.2 s) | 7 hyperlinks; ‹ ☰ › nav | — |
| 3 | Flash floods strike where nobody is measuring | 3 | 4: Wipe ×3, Fade ×1 | Fade (0.9 s) | ‹ ☰ › nav | — |
| 4 | Many valleys, no gauges, coarse records | 2 | 7: Zoom ×3, Grow/Shrink (emphasis) ×3, Wipe ×1 | Push (up) (0.8 s) | ‹ ☰ › nav | — |
| 5 | Why existing approaches are not enough here | 2 | 5: Fly In ×3, Faded Zoom ×1, Grow/Shrink (emphasis) ×1 | Push (0.8 s) | ‹ ☰ › nav | — |
| 6 | HillScope AI in one picture | 3 | 5: Fly In ×3, Faded Zoom ×1, Fade ×1 | Fade (smooth) (0.9 s) | ‹ ☰ › nav | — |
| 7 | Four objectives | 2 | 4: Rise Up ×4 | Fade (0.8 s) | ‹ ☰ › nav | — |
| 8 | Key features — straight from the app | 1 | 18: Fade ×12, Faded Zoom ×6 | Pan (0.8 s) | ‹ ☰ › nav | — |
| 9 | Technology stack | 1 | 36: Fade ×30, Wipe ×6 | Reveal (0.9 s) | ‹ ☰ › nav | — |
| 10 | System architecture | 3 | 22: Wipe ×9, Faded Zoom ×8, Zoom ×5 | Fade (smooth) (0.9 s) | 8 click-to-reveal triggers; ‹ ☰ › nav | — |
| 11 | End-to-end workflow | 1 | 22: Fade ×8, Zoom ×6, Grow/Shrink (emphasis) ×6, Wipe ×1, Motion path ×1 | Push (0.8 s) | ‹ ☰ › nav | — |
| 12 | Data sources and processing | 1 | 30: Fly In ×8, Fade ×8, Wipe ×4, Grow/Shrink (emphasis) ×4, Motion path ×3, Fade (exit) ×3 | Wipe (0.8 s) | ‹ ☰ › nav | — |
| 13 | The core idea: judge each valley against valleys like it | 3 | 39: Zoom ×34, Fly In ×3, Fade ×1, Grow/Shrink (emphasis) ×1 | Fade (smooth) (0.9 s) | ‹ ☰ › nav | — |
| 14 | Five algorithms compete — a rule picks, blind to floods | 3 | 11: Fade ×6, Fly In ×3, Faded Zoom ×1, Grow/Shrink (emphasis) ×1 | Fade (0.8 s) | ‹ ☰ › nav | — |
| 15 | Three ways to be unusual | 5 | 30: Fade ×23, Motion path ×4, Fly In ×3 | Reveal (0.9 s) | ‹ ☰ › nav | — |
| 16 | The interface | 7 | 19: Zoom ×6, Grow/Shrink (emphasis) ×6, Fade ×6, Faded Zoom ×1 | Reveal (0.8 s) | ‹ ☰ › nav | — |
| 17 | User journey | 4 | 15: Fade ×8, Fly In ×4, Wipe ×3 | Push (up) (0.8 s) | ‹ ☰ › nav | — |
| 18 | A real run: Tehri sub-basin, 2001–2020 | 5 | 8: Fly In ×4, Wipe ×3 | Fade (0.8 s) | ‹ ☰ › nav | MP4 video |
| 19 | Do the groups carry flood information beyond elevation? | 4 | 9: Fade ×7, Faded Zoom ×1, Grow/Shrink (emphasis) ×1 | Fade (0.8 s) | ‹ ☰ › nav | — |
| 20 | Anomaly flags, and a surprise in the rainfall data | 6 | 17: Fade ×12, Wipe ×5 | Push (0.8 s) | ‹ ☰ › nav | — |
| 21 | Where HillScope AI is useful | 1 | 6: Rise Up ×5, Fade ×1 | Fade (smooth) (0.9 s) | ‹ ☰ › nav | — |
| 22 | Limitations we report openly | 3 | 6: Wipe ×6 | Wipe (0.8 s) | ‹ ☰ › nav | — |
| 23 | Roadmap | 1 | 10: Zoom ×4, Fly In ×4, Wipe ×1, Fade ×1 | Push (0.8 s) | ‹ ☰ › nav | — |
| 24 | What to remember | 1 | 6: Fly In ×4, Faded Zoom ×1, Grow/Shrink (emphasis) ×1 | Fade (smooth) (1 s) | ‹ ☰ › nav | — |
| 25 | Key sources (click to open DOI) | 0 | 1: Fade ×1 | Fade (0.7 s) | 14 hyperlinks; ‹ ☰ › nav | — |
| 26 | Thank you | 0 | 3: Fade ×2, Zoom ×1 | Morph (1.2 s) | back-to-contents link | — |

## Highlights

* **Cover (1):** automatic cinematic build — imagery fades in, title faded-zoom, tagline wipe, chips rise in sequence.
* **Contents (2) and closing (26):** Morph transition; the cover image and title (`!!bg`, `!!brand`) glide into place. Each contents row is a hyperlink to its section.
* **Architecture (10):** components and arrows build progressively; clicking any component in slideshow mode reveals a one-line explanation (interactive trigger sequence); clicking the banner hides it.
* **Workflow (11) and data pipeline (12):** motion-path indicators travel along the flow while each stage pulses in turn.
* **Peer comparison (15):** each red dot slides along a motion path from the peer median to the catchment's real value.
* **Interface (16):** numbered markers pop in with emphasis, then a magnified inset of the real results panel.
* **Charts (14, 19, 20):** native, editable charts. Each series is its own aligned chart layer, so series appear one click at a time.
* **Demo (18):** embedded MP4 (20 s, 720p) built by PowerPoint from genuine app screenshots of the Tehri run; plays and loops when the slide opens.

## Limitations and what could not be verified

* **Morph** is written directly into the slide XML (`p159:morph`, fade fallback) because this machine's PowerPoint interop exposes no Morph constant. It needs PowerPoint 2019/365; older versions show the fade fallback.
* **Chart builds:** PowerPoint's own *by series* chart build was refused through automation for these charts, so series reveal uses stacked chart layers. To edit a chart's numbers, change the same value in every layer (`chart_*_s0`, `_s1`, …).
* **Visual timing:** the automated slideshow run confirms the show plays and advances. Animation smoothness and timing were not judged by eye in a live show. Rehearse once in Slide Show mode.
* **Mouse clicks:** the click-to-reveal triggers on slide 10 and hyperlink clicks were verified structurally (targets read back from the file), not by physically clicking during a show.
* **PDF:** the PDF shows each slide's final state. It has no animations, transitions, video playback or click-to-reveal behaviour; on slide 10 it shows the last explanation banner.
* **Connected design tools** (Gamma, Canva, Figma, Adobe, HyperFrames) were not used to generate slides. Their exports would be static or would need re-building in PowerPoint to carry native animations, and would send project content to third-party services. All visuals are native PowerPoint shapes, genuine app screenshots and the project's own figures.
* **Fonts:** Segoe UI, Segoe UI Light, Segoe UI Semibold and Bahnschrift ship with Windows. On macOS PowerPoint will substitute fonts.
