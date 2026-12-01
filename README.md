# HillScope AI

**Himalayan catchment anomaly detection & behaviour intelligence for flash-flood susceptibility assessment.**

Hill catchments that receive similar rainfall can respond very differently. HillScope AI uses
**unsupervised machine learning** on real terrain, rainfall and land-surface data to answer three
questions:

1. Which catchments show unusual environmental behaviour? (Isolation Forest, Local Outlier Factor)
2. Why are they different from comparable catchments? (peer-relative deviations within behaviour
   groups or terrain-similar neighbours, with feature-level explanations)
3. Do these patterns relate to independently recorded floods better than elevation bands?

Behaviour discovery (five clustering algorithms) and anomaly detection are combined: behaviour
groups become the peer groups that anomalies are judged against.

> HillScope discovers behavioural similarity and *potential* susceptibility patterns. It does not
> predict flash floods, and clustering does not establish causation. No observed discharge is
> available for these catchments; hydrological response is represented by clearly labelled
> **estimated** proxies.

## Live demo

**https://surendra-01-yadav.github.io/hillscope-ai/**

The public site is a **read-only snapshot**: it replays 40 discovery runs that were genuinely
computed on the full datasets (both regions, 2001–2020, every feature set × algorithm, plus K-Means
on the 10-year periods), including each run's recorded pipeline log and its PDF report. New
clustering, other configurations and data acquisition need the local backend (below).

## What's inside

* **Real data only** — HydroBASINS L12 catchments, Copernicus GLO-90 DEM, CHIRPS v2.0 daily rainfall
  (2001–2020), ERA5/ERA5-Land, ESA WorldCover, SoilGrids, HydroRIVERS, India Flood Inventory (IMD),
  Dartmouth Flood Observatory. See [docs/DATASETS.md](docs/DATASETS.md).
* **~36 documented features** in terrain, rainfall, surface and response-proxy groups, each tagged
  observed / remotely sensed / model-derived / estimated.
* **Five unsupervised algorithms** — K-Means, Ward hierarchical, DBSCAN, HDBSCAN, Gaussian Mixture —
  with hyperparameter sweeps, silhouette / Davies–Bouldin / Calinski–Harabasz, bootstrap stability,
  and defensible model selection that never uses flood records.
* **Mandatory elevation-band baseline**, compared on internal metrics and event association.
* **Independent historical validation** (concurrent and out-of-period windows, all floods vs
  flash-flood/cloudburst records).
* **Anomaly detection** — Isolation Forest (primary), LOF and peer-relative analysis with traceable
  per-feature explanations; scores are unusualness, never flood probabilities.
* **Geospatial intelligence UI** with four sections — Monitor, Detect, Validate, Reports — a catchment
  investigation panel, a guided demo, and PDF reports (per run and per catchment).
* Methodology and limitations: [docs/METHODOLOGY.md](docs/METHODOLOGY.md) · Architecture & API:
  [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Requirements

* Python 3.11+ (tested on 3.13) with GDAL-backed wheels for rasterio/pyogrio (standard pip wheels work on Windows, macOS, Linux)
* Node.js 20+ (tested on 26)
* Internet access for the first data acquisition (~0.5 GB per region, no API keys needed)

## Run locally

### 1. Backend

```bash
cd backend
python -m pip install -r requirements.txt
```

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

API docs: http://127.0.0.1:8000/docs

### 2. Acquire real data (one time, cached)

From the UI (Explore → *Acquire & prepare data*) or the CLI:

```bash
cd backend
python -m app.cli acquire --region uttarakhand --period 2001-2020
```

```bash
python -m app.cli acquire --region himachal --period 2001-2020
```

CHIRPS rainfall (via the IRI Data Library) is the slow step — roughly 2–3 minutes per region-year,
four years in parallel. Everything is cached under `data/raw` with a provenance manifest; later runs
reuse it. `python -m app.cli status --region uttarakhand` shows what is cached.

### 3. Frontend

```bash
cd frontend
npm install
```

```bash
npm run dev
```

Open http://localhost:5173. The dev server proxies `/api` to `127.0.0.1:8000`.

### 4. Using the map

1. The app opens on plain satellite imagery.
2. Choose a **location** from the list (river sub-basin, district, or town), or use **Select catchment**, **Draw rectangle** or **Draw polygon** on the right.
3. Pick the observation period and press **RUN DETECTION**. The model is fitted on all hill catchments of the region; only anomalous catchments *inside your area* are outlined.
4. Click an outlined catchment to investigate it (score, drivers, peers, neighbours, recorded floods, PDF).
5. Optional layers (rainfall, elevation/slope, soil moisture, rivers, flood events) are in **Layers** and are clipped to the selected area. Advanced ML settings are behind ⚙.

### 5. Demo walkthrough

Click **Demo** (bottom of the left rail). It walks through: real region map → configuration →
**Discover Groups** (runs the real pipeline, ~30 s) → inspect and compare groups → historical
validation vs elevation baseline → PDF report. Previously computed experiments can be replayed
instantly ("Replay cached experiment" in Discover, or Reports → Experiment history); cached results
are labelled with their computation time and dataset version.

## Rebuilding the public snapshot

```bash
cd backend
python -m app.snapshot_runs prepare
python -m app.snapshot_runs run
python -m app.export_static --out ../frontend/public/static
cd ../frontend
npm run build:snapshot
```

The site in `frontend/dist-snapshot/` is published to the `gh-pages` branch (GitHub Pages).

## Tests

```bash
cd backend
python -m pytest -q
```

Unit tests cover preprocessing, all algorithms, metrics, noise handling, reproducibility, baseline,
model persistence, rainfall indices (incl. no look-ahead), geometry, zonal statistics, event
association and API validation/failure handling. Tests marked `realdata` check schemas, CRS,
duplicates, spatial/temporal coverage and units on the cached real datasets, and run the full
end-to-end workflow (clustering job → results → validation → baseline → PDF). They skip
automatically if the data has not been acquired.

```bash
cd frontend
npm test
```

Frontend tests cover navigation, map rendering mode, catchment selection, the discovery workflow,
cluster highlighting/comparison, validation view and report download.

## Project layout

```
backend/app     data ingestion · features · ml · validation · reports · API · jobs · CLI
backend/tests   pytest suites
frontend/src    React app (pages/, components/, api.ts, store.tsx)
data/           caches, SQLite DB, models, reports (git-ignored)
docs/           DATASETS.md · METHODOLOGY.md · ARCHITECTURE.md
```

## Citation of data

Lehner & Grill 2013 (HydroSHEDS); Funk et al. 2015 (CHIRPS); Muñoz-Sabater et al. 2021 (ERA5-Land);
Hersbach et al. 2020 (ERA5); Zanaga et al. 2022 (WorldCover); Poggio et al. 2021 (SoilGrids 2.0);
Saharia et al. 2021 (India Flood Inventory); Brakenridge, Dartmouth Flood Observatory;
Runfola et al. 2020 (geoBoundaries); Copernicus DEM © DLR/Airbus, provided under COPERNICUS by the
European Union and ESA.
