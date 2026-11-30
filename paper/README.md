# HillScope AI — IEEE-style paper

| File | What it is |
|---|---|
| `hillscope_ieee.pdf` | Final 7-page, two-column A4 paper (typeset with ReportLab in IEEE conference layout) |
| `hillscope_ieee.docx` | Editable Word version (two-column section, same content and figures) |
| `hillscope_ieee.tex` | IEEEtran LaTeX source (`\documentclass[conference,a4paper]{IEEEtran}`); compile on Overleaf or any TeX install with `figures/` alongside |
| `figures/` | One-column figures, 300 dpi PNG plus vector PDF (the map is PNG only) |
| `references.txt` | The 31 references in IEEE style, in citation order |
| `content.py` | Single source of the text; `build_paper.py` renders it to LaTeX, PDF and DOCX |
| `make_figures.py` | Regenerates every figure from the stored runs (`data/processed/runs/*.json`) |

Rebuild: `python paper/make_figures.py` from the repository root, then `python build_paper.py` inside `paper/`.

Every figure is one column wide: no `figure*`, no `\textwidth`, and every figure uses `width=0.95\columnwidth`.
Author details (Surendra, Department of Computer Science and Engineering, Lovely Professional University), the course INT-396 acknowledgment, the repository URL and the DFO access date (23 Nov 2026, from the data manifest) are filled in.
Every number in the paper comes from runs b9bdd9fc918f, ed22137caa40 and 3e2027cad5dc, and from the latest auto run for each region and feature set.
The references were checked against Crossref/doi.org. Kirpich (1940) and the DFO archive have no DOI.
