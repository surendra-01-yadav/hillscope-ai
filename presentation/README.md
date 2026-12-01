# HillScope AI — conference presentation

## Deliverables (`output/`)

| File | What it is |
|---|---|
| `HillScope_AI_Presentation.pptx` | Final editable deck: 26 slides, 16:9, native animations and transitions, Morph, clickable navigation, click-to-reveal architecture, embedded MP4 |
| `HillScope_AI_Presentation.pdf` | PDF export: static, final state of each slide, no animations, video or interactivity |
| `SPEAKER_NOTES.md` | What to say, what each slide shows, key technical points and transitions (the same notes are inside the PPTX) |
| `ANIMATION_INTERACTION_REPORT.md` | Per-slide effects, transitions, links and media, how each was verified, and what could not be verified |

## Assets (`assets/`)

* `screens/`: genuine screenshots of the running app, captured with headless Chrome at 2400×1350 from a real run on the Tehri sub-basin (run `8a5abdab583b`).
* `processed/`: crops and darkened backgrounds made from those screenshots, plus the paper figures.
* `media/walkthrough_tehri.mp4`: 20-second walk-through rendered by PowerPoint from the genuine screenshots.
* `peer_4120725690.json`: real peer statistics from the API, used for the animated peer chart.

## Rebuild (Windows with PowerPoint; API on :8000 and web on :5173 running for the capture step)

```bash
python presentation/tools/capture_app.py
```

```bash
python presentation/tools/prepare_assets.py
```

```bash
python presentation/tools/build_deck.py
```

```powershell
presentation/tools/make_video.ps1 -Screens presentation/assets/screens -Out presentation/assets/media/walkthrough_tehri.mp4
presentation/tools/apply_animations.ps1 -Base presentation/build/hillscope_base.pptx -SpecPath presentation/build/anim_spec.json -Video presentation/assets/media/walkthrough_tehri.mp4 -OutPptx <abs>/output/HillScope_AI_Presentation.pptx -OutPdf <abs>/output/HillScope_AI_Presentation.pdf -Report presentation/build/verify.json
python presentation/tools/finalize_morph.py presentation/output/HillScope_AI_Presentation.pptx 2,26
presentation/tools/slideshow_test.ps1 -Pptx <abs>/output/HillScope_AI_Presentation.pptx -Report presentation/build/slideshow_test.json
python presentation/tools/write_reports.py
```

Placeholders to fill in: presenter name, department, institution, date, e-mail and repository URL (slides 1 and 26).
