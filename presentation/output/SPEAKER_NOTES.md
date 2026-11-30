# HillScope AI — speaker notes

Suggested length: about 25–30 minutes plus questions (≈ 1–1.5 min per slide).

## Slide 1 — HillScope AI

WHAT TO SAY: Flash floods in the Himalaya hit small, steep valleys that almost nobody measures. HillScope AI
does not try to predict floods. It asks a narrower question we can answer honestly: which hill catchments behave
alike, and which behave unlike their peers?
SHOWS: the real Tehri sub-basin result from the app, with flagged catchments in red and orange.
TRANSITION: "Here is how the next twenty minutes are organised."

## Slide 2 — What we'll cover

WHAT TO SAY: Seven parts: the problem, our solution, the architecture, the method, a live demo on real data,
the results (including the ones that did not favour us), and where it goes next.
INTERACTIVE: each row is a hyperlink. The ☰ button on every slide returns here.
TRANSITION: "Let's start with why this problem matters."

## Slide 3 — Flash floods strike where nobody is measuring

WHAT TO SAY: This is the actual Himalayan front as our app shows it. Flash floods here are fast and local; the
rain that causes them is often convective and poorly gauged; and the records we have are mostly by district.
SOURCES: Gaume 2009, Borga 2011 (flash floods in small basins); Dimri 2017 (cloudbursts); Saharia 2021 (IFI).
CLICKS: three facts appear one by one.
TRANSITION: "So what exactly is the problem we can solve?"

## Slide 4 — Many valleys, no gauges, coarse records

WHAT TO SAY: We analyse 708 hill catchments. We have no discharge measurements for them, and most flood records
only say which district was hit. A supervised "flood predictor" would learn district sizes, not hydrology.
So we reframe the problem as hydrologic similarity: group catchments by behaviour, and find the odd ones out.
NUMBERS: 322 + 386 catchments; 170 Uttarakhand records (100 IFI district-level, 63 DFO) — from the project data.
TRANSITION: "Why not use existing approaches?"

## Slide 5 — Why existing approaches are not enough here

WHAT TO SAY: Supervised prediction needs labels we do not have. Hydrological models need calibration data that is
restricted. Elevation zoning is simple and surprisingly strong in mountains, so we keep it as the baseline every
result must beat. HillScope fills the gap with similarity-based screening.
NOTE: these are general characteristics of the approaches, not measurements from this project.
TRANSITION: "Here is the solution in one picture."

## Slide 6 — HillScope AI in one picture

WHAT TO SAY: The screenshot is the real application after a run on the Tehri sub-basin. Three ideas: discover
groups of similar catchments; flag catchments that differ from their group; and only afterwards compare with flood
history against a simple baseline. The red and orange polygons are anomalous catchments — unusual behaviour, not
flood probability.
TRANSITION: "What did we set out to achieve?"

## Slide 7 — Four objectives

WHAT TO SAY: Four objectives. Reproducibility: every input is fetched from its provider and logged. Discovery
without labels. Explanations that a planner can read. And honest evaluation against flood records and an
elevation baseline, delivered through a web map and PDF reports.
TRANSITION: "Here is what that looks like in the product."

## Slide 8 — Key features — straight from the app

WHAT TO SAY: Every tile is a genuine screenshot from the running application. A location list instead of free-text
search (25 districts, 46 sub-basins, 115 towns); drawing tools; one RUN button with a live log of the real
pipeline stages; six thematic layers that state resolution and nature; an investigation panel for each catchment;
and reports with provenance.
TRANSITION: "What is it built with?"

## Slide 9 — Technology stack

WHAT TO SAY: A Python back end — FastAPI, SQLAlchemy over SQLite, scikit-learn and hdbscan for the ML, GeoPandas,
Rasterio and Xarray for geodata, ReportLab for PDFs. A React and TypeScript front end with MapLibre for the map.
72 back-end and 10 front-end automated tests. No API keys are needed: all data sources are open.
TRANSITION: "How do these pieces talk to each other?"

## Slide 10 — System architecture

WHAT TO SAY: The user works in the browser. The React front end calls a FastAPI back end. A run is a background
job: the job executor drives the ML pipeline, which reads cached open data and writes results to storage. Outputs
— layers, anomaly records and PDF reports — flow back to the map.
CLICKS: three clicks build the diagram (user path, pipeline, data/storage/outputs), arrows draw themselves.
INTERACTIVE: in slideshow mode, click any component box to show a one-line explanation; click the banner to hide it.
TRANSITION: "Now let's follow one run from start to finish."

## Slide 11 — End-to-end workflow

WHAT TO SAY: Six steps. Choose an area, press RUN, the pipeline runs, results appear on the map, you investigate a
catchment, and you can download a PDF assessment. The amber dot travels the path to show one run.
TECHNICAL POINT: the model is fitted state-wide so a catchment is always compared with regional peers; the area of
interest only filters what is reported (≥ 20% overlap).
TRANSITION: "Where does the data come from, and what happens to it?"

## Slide 12 — Data sources and processing

WHAT TO SAY: Seven open datasets feed the features; flood records (IFI, DFO) are held back for validation only.
Data is cached with a provenance manifest. We compute 36 features per catchment, then impute, log-transform skewed
ones, remove near-duplicates (Spearman |ρ| > 0.9) and scale robustly. In Uttarakhand that leaves 322 × 32.
ANALOGY: like preparing ingredients — wash, cut, weigh — before cooking.
CLICK: the amber packets flow through the stages.
TRANSITION: "With the data ready, what is the core idea?"

## Slide 13 — The core idea: judge each valley against valleys like it

WHAT TO SAY: The analogy: a doctor judges a child's height against children of the same age. We do the same:
first group catchments that behave alike (GROUP), then ask which catchment is far from its group (COMPARE — the red
dot), and only at the end check against flood history and a simple elevation baseline (CHECK).
NOTE: the dots are an illustration, not project data.
TRANSITION: "How exactly do we group them?"

## Slide 14 — Five algorithms compete — a rule picks, blind to floods

WHAT TO SAY: We do not trust one algorithm. Five compete. Each is swept over its parameters and scored on
separation (silhouette, Davies–Bouldin, Calinski–Harabasz) and on stability — refit on 15 random 80% subsets and
compare with the adjusted Rand index. A composite score Q chooses, with penalties for tiny clusters, too much noise
and trivial two-group splits. Q never sees flood data.
RESULT (real): Uttarakhand chose K-Means k=3, silhouette 0.290, stability 0.93. HDBSCAN had the highest silhouette
(0.352) but called 35% of catchments noise.
CHART: series appear one at a time.
TRANSITION: "Now, how do we spot the unusual ones?"

## Slide 15 — Three ways to be unusual

WHAT TO SAY: Three detectors answer three questions. Isolation Forest: how easy is it to isolate this catchment
with random cuts? LOF: is it much lonelier than its neighbours? Peer deviation: which features are far from its own
group's typical values — this one gives the explanation.
REAL EXAMPLE: catchment 4120725690 in the Tehri sub-basin (extreme). Against 105 peers it has much lower monsoon
soil moisture (0.22 vs 0.39), lower soil organic carbon (51 vs 91 g/kg), more rain in short bursts (0.29 vs 0.21)
and gentler slopes (23° vs 31°). Each red dot slides from the peer median to the catchment's real value.
CAVEAT: two of these drivers are model-derived; a flag means "look closer", not "danger".
TRANSITION: "Let's see it in the application."

## Slide 16 — The interface

WHAT TO SAY: A genuine screenshot after a run on the Tehri sub-basin. (1) choose a location and period;
(2) one RUN button; (3) flagged catchments drawn on their real HydroBASINS polygons; (4) the results panel —
48 analysed, 8 anomalous, 1 extreme, ranked with the main driver; (5) legend and data credits, including the run
id; (6) tabs for analysis, validation and reports.
CLICKS: numbered markers pop in one by one; the last click zooms into the real results panel.
TRANSITION: "Here is the journey a user takes."

## Slide 17 — User journey

WHAT TO SAY: Four steps, all genuine screenshots. Pick a location from the list; the area is outlined (Tehri,
7,367 km², 48 catchments); press RUN and watch the real pipeline stages (in this run: CHIRPS 20/20 years ready, 322
hill catchments retained of 386, 32 features after pruning); then read the ranked results.
TRANSITION: "Let's look at what that run produced."

## Slide 18 — A real run: Tehri sub-basin, 2001–2020

WHAT TO SAY: This is a real run. Input: the Tehri sub-basin, 48 catchments, 2001–2020. Processing: the model is
fitted on all 322 Uttarakhand catchments so peers are regional. Output: 8 anomalous catchments — 4 unusual, 3 high,
1 extreme. The top catchment's strongest driver is low monsoon soil moisture. WorldCover marks 19.05 km² as
built-up inside the area — shown as exposure context, not risk.
VIDEO: built only from screenshots of the running app; it auto-plays.
TRANSITION: "Does any of this relate to real floods? Here are the results."

## Slide 19 — Do the groups carry flood information beyond elevation?

WHAT TO SAY: The key test. For each grouping we ask how strongly flood counts in 2021–2023 — years the features
never saw — differ between groups (ε², from Kruskal–Wallis). We compare with elevation bands of the same size.
In Uttarakhand, rain-response groups reached 0.25 versus 0.18: they carried information beyond elevation.
In Himachal Pradesh, elevation bands won everywhere, and the HDBSCAN split with the best internal score carried
essentially no flood signal. Internal cluster quality is not the same as real-world relevance.
CLICKS: groups series, then baseline series, then the two take-aways.
TRANSITION: "What about the anomaly flags, and the data itself?"

## Slide 20 — Anomaly flags, and a surprise in the rainfall data

WHAT TO SAY: Left: Isolation Forest flagged 44 of 322 Uttarakhand catchments and 51 of 386 in Himachal. Flagged
catchments in Uttarakhand had about 15% more flood records per catchment-year (p = 0.026), but within elevation
bands the flash-flood ratio was below one, and Himachal was near one. So the flags are for investigation, not risk.
Right: a finding we did not expect. Annual CHIRPS rainfall over Uttarakhand steps up around 2009–2010 (Pettitt
change point 2010, p = 0.0018, +79%). That looks like a change in the product's inputs rather than the climate.
We did not alter the data; the reports flag it and users can compare 2001–2010 with 2011–2020.
TRANSITION: "So where is this useful?"

## Slide 21 — Where HillScope AI is useful

WHAT TO SAY: Realistic uses: deciding which valleys to survey first; reasoning by analogy from well-studied
catchments; auditing input data; producing reproducible area reports; and teaching. It is a screening and
exploration aid — not a forecast and not an early-warning system.
TRANSITION: "We should be clear about its limits."

## Slide 22 — Limitations we report openly

WHAT TO SAY: Six limitations. Flood records are district-level, so effects are small. There is no measured flow,
so response features are rough estimates. The CHIRPS step affects rainfall averages. ERA5 is too coarse for
cloudbursts. The model-selection weights are a judgement call. And built-up land is exposure, not risk.
TRANSITION: "These limits point directly to the next steps."

## Slide 23 — Roadmap

WHAT TO SAY: The roadmap follows from the limits: a catchment-level event inventory; gauged discharge for a few
test basins; a second rainfall product to check the CHIRPS step; and uncertainty from multiple seeds, plus PostGIS
and more states. All of this is proposed, not done.
TRANSITION: "To wrap up."

## Slide 24 — What to remember

WHAT TO SAY: Problem — fast floods in ungauged valleys with coarse records. Solution — similarity-based screening:
group, compare to peers, check afterwards. Implementation — open data to 36 features, five clustering and three
anomaly methods, served by FastAPI to a React map and PDF reports. Impact — where the rain regime varies, the
groups beat elevation bands; where it doesn't, we say so.
TRANSITION: "References are on the next slide; then questions."

## Slide 25 — Key sources (click to open DOI)

WHAT TO SAY: Key data and method sources; every DOI is clickable in slideshow mode. All project numbers come from
stored runs of the application.
TRANSITION: "Thank you."

## Slide 26 — Thank you

WHAT TO SAY: Thank you. Happy to take questions — and happy to run the app live on another valley.
INTERACTIVE: "Back to contents" jumps to the contents slide.
