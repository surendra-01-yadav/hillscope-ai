"""Single source of the paper text. build_paper.py renders it to LaTeX, PDF and DOCX.

Inline markup: <i>, <b>, <sub>, <sup>; citations as [@key] or [@key1,key2].
Every number below comes from the stored HillScope runs (see paper/figure_facts.json and data/processed/runs).
"""

TITLE = ("HillScope AI: Unsupervised Discovery of Hill-Catchment Behaviour Groups and Peer-Relative "
         "Anomalies for Flash-Flood Susceptibility Screening in the Western Himalaya")

AUTHORS = [
    ("Surendra", "Department of Computer Science and Engineering, B.Tech CSE (AI & ML)",
     "Lovely Professional University", "Phagwara, Punjab, India", "surendrayadav226624@gmail.com"),
]

ABSTRACT = (
    "Flash floods in the Indian Himalaya strike small, steep and mostly ungauged catchments, and the flood records "
    "that do exist are reported at district level. Supervised prediction is therefore poorly posed at catchment scale. "
    "We describe HillScope AI, an open system that asks a narrower question: which hill catchments behave alike, and "
    "which behave unlike their peers, given terrain, rainfall regime and surface properties alone. The system builds "
    "36 candidate features for 322 HydroBASINS level-12 catchments in Uttarakhand and 386 in Himachal Pradesh from "
    "Copernicus GLO-90, CHIRPS v2.0, ERA5/ERA5-Land, ESA WorldCover and SoilGrids. It compares five clustering "
    "algorithms with internal metrics and bootstrap stability, flags anomalous catchments with Isolation Forest, "
    "Local Outlier Factor and a peer-relative robust deviation score, and only afterwards compares the results with "
    "historical flood records against an elevation-band baseline. In Uttarakhand, groups built from rainfall-response "
    "features separated out-of-period (2021–2023) district flood counts more strongly than elevation bands of the "
    "same size (ε² = 0.25 versus 0.18). In Himachal Pradesh, elevation bands were consistently stronger, and the "
    "clustering with the best silhouette (0.455) carried almost no event signal. Anomalous catchments showed rate "
    "ratios of 0.96–1.15 for all events, too weak to treat as a risk signal. We also report an apparent step change "
    "in the CHIRPS series around 2009–2010 (Pettitt p = 1.8 × 10<sup>−3</sup>). The system is a screening and "
    "exploration aid, not a flood forecast."
)

KEYWORDS = ("Unsupervised learning, catchment classification, anomaly detection, flash floods, Himalaya, "
            "Isolation Forest, HDBSCAN, geospatial machine learning")

# Each block: ("h1", text) | ("h2", text) | ("p", text) | ("fig", file, caption, label)
#             | ("table", label, caption, header, rows, colfrac) | ("eq", latex, label) | ("list", [items])
BODY = [
    ("h1", "Introduction"),
    ("p", "Short, intense rainfall over steep Himalayan terrain can turn a quiet stream into a destructive flood within "
          "an hour or two. The Indian states of Uttarakhand and Himachal Pradesh see such events most monsoon seasons, "
          "often attributed to convective bursts that are poorly sampled by rain gauges [@dimri]. Flash floods are hard "
          "to study anywhere because they are local, fast and seldom measured [@gaume,borga]. In the Western Himalaya "
          "the problem is sharper still. Gauged discharge for small catchments is either absent or held by agencies "
          "under restricted access, and the most complete national flood inventory locates most hill-state records "
          "only to a district [@saharia]."),
    ("p", "These constraints shape what machine learning can honestly do. A supervised model that predicts floods per "
          "catchment would need catchment-level labels that do not exist; trained on district labels, it would mostly "
          "learn district size and reporting density. We therefore set the target lower and treat the problem as one "
          "of <i>hydrologic similarity</i> [@wagener,sawicz]. If catchments can be grouped by how their terrain, "
          "rainfall regime and surface ought to shape a rapid response, then planners can reason by analogy, and "
          "catchments that differ sharply from their group can be singled out for a closer look."),
    ("p", "This paper describes HillScope AI, a working system built around that idea, and reports what it found on "
          "real public data. Our contributions are:"),
    ("list", [
        "a reproducible pipeline that derives 36 terrain, rainfall-regime, surface and estimated response features for "
        "708 hill catchments from open global datasets, with provenance recorded for every download;",
        "a comparison of five clustering algorithms on internal quality and bootstrap stability, with a selection rule "
        "that never sees flood records;",
        "a three-method anomaly layer that explains each flagged catchment through peer-relative deviations;",
        "an honest post-hoc evaluation against district-level flood records and an elevation-band baseline, including "
        "results that do not favour the method, and a data-quality finding in the CHIRPS series.",
    ]),
    ("p", "Throughout, we use <i>susceptibility screening</i> in a narrow sense. Nothing in the system forecasts floods, "
          "estimates probabilities, or maps inundation."),

    ("h1", "Related Work"),
    ("p", "Catchment classification has a long history in hydrology. Wagener et al. [@wagener] framed it as a route to "
          "transferring knowledge to ungauged basins, and Sawicz et al. [@sawicz] showed that signatures of catchment "
          "function, computed from streamflow, cluster into regionally coherent groups. Our setting lacks streamflow, "
          "so we cluster on physical descriptors and rainfall climatology instead and accept that these are only "
          "indirect stand-ins for function. Work on European flash floods [@gaume,borga] stresses that events are "
          "concentrated in small catchments and that systematic data must be assembled from scattered post-event "
          "surveys, a situation that closely matches the Himalayan one [@dimri]."),
    ("p", "On the machine-learning side we rely on established methods: K-Means, Ward's agglomerative clustering "
          "[@ward], DBSCAN [@ester], HDBSCAN [@campello,mcinnes] and Gaussian mixtures, all as implemented in "
          "scikit-learn [@pedregosa] or the hdbscan library. Cluster quality is judged with the silhouette [@rousseeuw], "
          "the Davies–Bouldin [@db] and Calinski–Harabasz [@ch] indices, and stability with the adjusted Rand index "
          "[@hubert]. For anomalies we use Isolation Forest [@liu] and the Local Outlier Factor [@breunig]. None of "
          "these choices is new. What we add is the way they are combined, constrained and checked against an "
          "explicit, simple baseline."),

    ("h1", "Study Area and Data"),
    ("p", "The study covers the hill portions of Uttarakhand and Himachal Pradesh (Fig. 1). Catchments are HydroBASINS "
          "level-12 units [@lehner] whose mean elevation is at least 500 m and whose area is at least 10 km², clipped "
          "to state boundaries from geoBoundaries [@runfola]. This yields 322 catchments in Uttarakhand and 386 in "
          "Himachal Pradesh. Table I lists the inputs. All files are fetched from their providers, cached, and "
          "recorded in a manifest with URL, retrieval time, size and SHA-256 hash; a failed download is reported as "
          "missing, never filled with substitute values."),
    ("fig", "fig2_study_area.png", "Study area. HydroBASINS level-12 hill catchments (mean elevation ≥ 500 m, area "
            "≥ 10 km²) in Himachal Pradesh (green, n = 386) and Uttarakhand (blue, n = 322). The outlined area is the "
            "Tehri sub-basin used as the area-of-interest case study in Section VI-D.", "fig:area"),
    ("table", "tab:data", "Datasets Used",
     ["Dataset", "Resolution", "Use"],
     [["HydroBASINS L12 [@lehner]", "vector", "catchment units"],
      ["HydroRIVERS v1.0 [@lehner]", "vector", "drainage density"],
      ["Copernicus GLO-90 [@copdem]", "90 m", "terrain"],
      ["CHIRPS v2.0 daily [@funk]", "0.05°", "rainfall regime"],
      ["ERA5 hourly [@hersbach]", "0.25°", "sub-daily intensity"],
      ["ERA5-Land [@munoz]", "0.1°", "soil moisture"],
      ["ESA WorldCover 2021 [@zanaga]", "10 m", "land cover"],
      ["SoilGrids 2.0 [@poggio]", "250 m", "topsoil texture, SOC"],
      ["India Flood Inventory v3 [@saharia]", "district", "validation only"],
      ["DFO archive [@dfo]", "regional", "validation context"]],
     [0.46, 0.2, 0.34]),
    ("p", "Daily CHIRPS [@funk] grids were obtained as bounding-box subsets from the IRI/LDEO Data Library, one quarter "
          "of a year per request, because full-year requests repeatedly timed out. Hourly ERA5 precipitation "
          "[@hersbach] and ERA5-Land soil moisture [@munoz] were sampled through the Open-Meteo archive interface. "
          "Flood records come from the India Flood Inventory (IFI) v3 [@saharia] and the Dartmouth Flood "
          "Observatory (DFO) archive [@dfo]. IFI entries for the two states carry no coordinates, so we geolocate "
          "them by matching district names to administrative polygons; a catchment is credited with an event when it "
          "intersects that district. Uttarakhand has 170 records in total (100 district-level IFI, 63 DFO); "
          "the windowed counts used for each region are given in Section VI. DFO extents often cover a whole state, so they are shown on the map but kept out "
          "of the default statistics. Gauged discharge from national agencies was not accessible and is not used."),

    ("h1", "Methods"),
    ("h2", "Feature Engineering"),
    ("p", "For each catchment we compute 36 candidate features in four families. <i>Terrain</i>: area, mean and range "
          "of elevation, mean and standard deviation of slope, fraction of steep ground, the Melton ruggedness ratio "
          "[@melton], the hypsometric integral, drainage density, compactness and elongation. <i>Rainfall regime</i> "
          "(CHIRPS, per selected period): annual total, Rx1day, Rx3day and Rx7day maxima, mean wet-day intensity, "
          "heavy-rain day counts, coefficients of variation, monsoon share, the precipitation concentration index "
          "[@oliver], and the largest 7-day antecedent total before annual maxima. <i>Sub-daily and surface</i>: the "
          "99th percentile of ERA5 hourly precipitation, an hourly concentration fraction, ERA5-Land monsoon soil "
          "moisture, WorldCover class fractions and SoilGrids clay, sand and organic carbon."),
    ("p", "The fourth family consists of <i>estimated response proxies</i>. Main-stream length L (km) is estimated from "
          "area A (km²) with Hack's law [@hack], and a time of concentration T<sub>c</sub> from the Kirpich formula "
          "[@kirpich] using mean slope S:"),
    ("eq", r"L = 1.4\,A^{0.6},\qquad T_c = \frac{0.0195\,(1000\,L)^{0.77}\,S^{-0.385}}{60}", "eq:tc"),
    ("p", "with T<sub>c</sub> in hours. A rapid-response proxy is then Rx1day/T<sub>c</sub>. Both are coarse "
          "empirical estimates: Kirpich was fitted on small agricultural catchments, not Himalayan valleys. The system "
          "labels them as <i>estimated</i> wherever they appear and never presents them as measured response."),
    ("h2", "Preprocessing"),
    ("p", "Missing values (rare, mostly from partial raster coverage) are imputed with the regional median and counted "
          "per catchment. Features with skewness above one receive a log1p transform. Pairs with Spearman |ρ| > 0.9 "
          "are pruned, keeping the more interpretable member; in Uttarakhand this removed steep-ground fraction, mean "
          "daily rainfall, wet-day intensity and 50-mm day counts, leaving 32 features. Features are then robustly "
          "scaled by median and inter-quartile range and winsorised at ±5 so that a few extreme catchments cannot "
          "dominate distances."),
    ("h2", "Behaviour Discovery"),
    ("p", "Five algorithms are swept over their main parameters: K-Means and Ward clustering for k = 2–8, Gaussian "
          "mixtures with diagonal covariance for k = 2–8, DBSCAN over neighbourhood radii taken from quantiles of the "
          "k-distance curve, and HDBSCAN over minimum cluster sizes. Density methods degrade in high dimensions, so "
          "DBSCAN and HDBSCAN run in a PCA space that retains 85% of the variance. For every candidate we compute the "
          "silhouette, Davies–Bouldin and Calinski–Harabasz indices and a stability score: the mean adjusted Rand "
          "index between the full-data labels and labels refitted on 15 random 80% subsamples."),
    ("p", "Silhouette alone tends to prefer k = 2, which is rarely useful to a planner. We therefore select the "
          "configuration that maximises a composite internal score"),
    ("eq", r"Q = 0.40\,s + 0.35\,a - 0.10\,\frac{\min(d_{DB},3)}{3} - P_{\mathrm{small}} - P_{\mathrm{noise}} - P_k",
     "eq:q"),
    ("p", "where s is the silhouette, a the stability, d<sub>DB</sub> the Davies–Bouldin index, and the penalties "
          "discourage clusters holding under 5% of catchments, noise fractions above 15%, k = 2, and k > 6. The weights "
          "were set by judgement before any validation was run and were not tuned afterwards. Crucially, Q never "
          "touches flood records."),
    ("p", "Three feature sets are offered: the full behavioural set, a rain-and-terrain subset, and a rain-response "
          "subset of rainfall extremes, sub-daily intensity, soil moisture and the response proxies. For each cluster "
          "the system writes a plain-language profile from the measured feature distributions, for example "
          "“high-altitude glaciated terrain”, and keeps estimated proxies out of the label unless measured "
          "evidence supports them."),
    ("h2", "Elevation-Band Baseline"),
    ("p", "Elevation alone explains a great deal in mountain hydrology, so any discovered grouping must beat it. The "
          "baseline splits catchments into equal-frequency mean-elevation bands. We compare against both a default "
          "three-band split and a split with the same number of groups as the chosen clustering (“same-k”), "
          "since more groups can separate counts more easily."),
    ("h2", "Anomaly Detection"),
    ("p", "Anomalies are computed on the same scaled matrix. Isolation Forest [@liu] (400 trees, automatic "
          "contamination, fixed seed) is the primary detector; its score is the negated <i>score_samples</i> output, "
          "and a catchment is flagged when the decision function falls below zero. LOF [@breunig] with 20 neighbours "
          "flags catchments whose local density is at least 1.5 times lower than that of their neighbours."),
    ("p", "The third detector asks a more local question: is this catchment unusual <i>among its own kind</i>? Each "
          "catchment's peers are the other members of its behaviour group, or its 25 nearest neighbours in terrain "
          "space when the group is small or the catchment is DBSCAN/HDBSCAN noise. For feature j and peer set P "
          "the robust deviation is"),
    ("eq", r"d_j = \frac{x_j - \mathrm{med}_P(x_j)}{\max\left(1.4826\,\mathrm{MAD}_P(x_j),\ 0.25\,\sigma_j\right)}",
     "eq:dev"),
    ("p", "where σ<sub>j</sub> is the regional standard deviation. The floor prevents near-constant peer groups, such as "
          "catchments with almost no bare ground, from turning trivial differences into huge deviations. The peer "
          "score is the root-mean-square of the three largest |d<sub>j</sub>|. Because the largest three of about 30 "
          "robust deviations are naturally large, the flag threshold is max(3, P<sub>85</sub>), where P<sub>85</sub> "
          "is the regional 85th percentile of peer scores."),
    ("p", "Severity follows from the primary score of flagged catchments: at or above the 99th percentile is "
          "<i>extreme</i>, at or above the 95th is <i>high</i>, and otherwise <i>unusual</i>. Catchments with more "
          "than 20% imputed features or fewer than eight peers are marked as having insufficient evidence instead. "
          "Explanations come from two sources: peer deviations for peer-flagged catchments, and an ablation for "
          "Isolation Forest, where each feature in turn is replaced by the regional median and the drop in anomaly "
          "score is recorded."),
    ("h2", "Post-Hoc Validation"),
    ("p", "Only after a model is fixed do we compare it with flood records. For each catchment we count recorded "
          "events in two windows: the concurrent window (2001–2020, matching the feature period) and an "
          "out-of-period window (2021–2023) that the features never saw. Differences in counts across groups are "
          "tested with the Kruskal–Wallis H statistic, and effect size is reported as"),
    ("eq", r"\varepsilon^2 = \frac{H - k + 1}{n - k}", "eq:eps"),
    ("p", "for k groups and n catchments. (This is the rank-based eta-squared estimator; we keep the symbol used in the "
          "software.) For anomalies we report the ratio of event rates per catchment-year in flagged versus normal "
          "catchments, a Mann–Whitney test, and the same ratio averaged within elevation bands, which removes the "
          "part of the association that elevation alone would explain."),
    ("h2", "Rainfall Homogeneity Check"),
    ("p", "Long-term rainfall means are only meaningful if the series is homogeneous. The assessment module applies the "
          "Pettitt change-point test [@pettitt] to area-averaged annual CHIRPS totals and prints a warning in the "
          "report when the change point is significant at 5%."),

    ("h1", "System Implementation"),
    ("p", "Fig. 2 summarises the architecture. The back end is written in Python with FastAPI, SQLAlchemy and SQLite "
          "(PostgreSQL-ready), and uses scikit-learn, hdbscan, GeoPandas, Rasterio and Xarray. Long operations run as "
          "background jobs whose stage messages come from the pipeline itself, so the progress shown to a user "
          "reflects work actually done. Results, models and preprocessing details are stored per run and can be "
          "replayed. With data cached, a full run including all sweeps, stability bootstraps and anomaly detection "
          "took 34–78 s on a laptop."),
    ("fig", "fig1_architecture.png", "System architecture. Flood records enter only at the post-hoc validation stage; "
            "they are never used for feature selection, model fitting or model choice.", "fig:arch"),
    ("p", "The front end (React, TypeScript, MapLibre GL) is map-first. A user picks a district, sub-basin or town "
          "from a list, or draws a rectangle or polygon, and presses a single Run button. The model is fitted on the "
          "whole state, so that peers and percentiles are regional, and results are reported for catchments that "
          "overlap the area of interest by at least 20%. Six thematic layers can be toggled: anomalous catchments, "
          "CHIRPS rainfall or its deviation from the period mean, classified elevation and slope, WorldCover built-up "
          "land, HydroRIVERS drainage, and historical flood evidence. Each layer states its native resolution and "
          "its nature (observed, remotely sensed, model-derived or estimated). A five-page A4 assessment report is "
          "generated on demand. The code base has 72 back-end and 10 front-end automated tests."),

    ("h1", "Results"),
    ("h2", "Algorithm Comparison"),
    ("p", "Table II and Fig. 3 compare the best configuration of each algorithm on the full feature set for "
          "2001–2020. In Uttarakhand, HDBSCAN reached the highest silhouette (0.352) but labelled 35% of catchments "
          "as noise, and Ward's method with k = 6 was the least stable (ARI 0.67). K-Means with k = 3 balanced "
          "separation (0.290) and stability (0.93) and was chosen. All five algorithms clearly beat the elevation "
          "bands on silhouette (0.092), which is expected: the bands were never built to be compact in feature space."),
    ("table", "tab:alg", "Best Configuration per Algorithm (Full Feature Set, 2001–2020)",
     ["Algorithm", "k", "Sil.", "DB", "CH", "Stab.", "Noise"],
     [["<b>Uttarakhand</b>", "", "", "", "", "", ""],
      ["K-Means*", "3", "0.290", "1.34", "101.3", "0.93", "0"],
      ["Ward", "6", "0.156", "1.65", "67.1", "0.67", "0"],
      ["DBSCAN", "3", "0.203", "0.90", "17.8", "0.92", "20"],
      ["HDBSCAN", "2", "0.352", "1.17", "101.7", "0.74", "113"],
      ["GMM", "2", "0.271", "1.46", "124.8", "0.99", "0"],
      ["Elev. bands", "3", "0.092", "2.62", "72.3", "–", "0"],
      ["<b>Himachal Pradesh</b>", "", "", "", "", "", ""],
      ["K-Means", "2", "0.379", "1.15", "204.5", "0.97", "0"],
      ["Ward", "2", "0.385", "1.10", "190.9", "0.65", "0"],
      ["DBSCAN", "3", "0.383", "1.19", "76.2", "0.92", "42"],
      ["HDBSCAN*", "2", "0.455", "0.79", "126.1", "0.89", "64"],
      ["GMM", "4", "0.178", "1.64", "129.4", "0.89", "0"],
      ["Elev. bands", "3", "0.158", "1.72", "121.1", "–", "0"]],
     [0.27, 0.07, 0.12, 0.11, 0.14, 0.12, 0.12],
     "* selected by the composite score Q. Sil. = silhouette, DB = Davies–Bouldin, CH = Calinski–Harabasz, "
     "Stab. = bootstrap ARI, Noise = catchments left unassigned."),
    ("fig", "fig3_models.png", "Silhouette and bootstrap stability of the best configuration of each algorithm, "
            "Uttarakhand, full feature set, 2001–2020. Noise fractions are shown for the density-based methods.",
     "fig:models"),
    ("p", "In Himachal Pradesh the picture differs. Here the composite score chose HDBSCAN (silhouette 0.455, "
          "stability 0.89), despite the k = 2 penalty, because no k ≥ 3 configuration came close. This region has a "
          "very strong elevation gradient from the Shivalik foothills to the trans-Himalaya, and the clean two-way "
          "split largely mirrors it."),
    ("h2", "Behaviour Groups Versus the Elevation Baseline"),
    ("p", "Table III reports the event association of the selected groupings and of the baseline. In Uttarakhand, "
          "with 50 concurrent and 36 out-of-period events, groups built on the full feature set separated event "
          "counts slightly <i>less</i> than elevation bands (ε² 0.124 versus 0.136 concurrent; 0.122 versus 0.145 "
          "out of period). The narrower feature sets did better. The rain-response grouping (K-Means, k = 4, "
          "15 features, silhouette 0.250, stability 0.95) reached ε² = 0.157 concurrently and 0.250 out of period "
          "(Kruskal–Wallis p ≈ 9 × 10<sup>−18</sup>), compared with 0.182 for four elevation bands. This is the "
          "strongest result in favour of the approach: a grouping chosen without flood data separated later floods "
          "better than the obvious alternative."),
    ("table", "tab:val", "Event Association (ε²): Discovered Groups Versus Same-k Elevation Bands",
     ["Region / feature set", "Model", "Concurrent", "Out-of-period"],
     [["<b>Uttarakhand</b>", "", "", ""],
      ["Full (32 feat.)", "KM k=3", "0.124 / 0.136", "0.122 / 0.145"],
      ["Rain + terrain (21)", "KM k=3", "0.155 / 0.136", "0.182 / 0.145"],
      ["Rain response (15)", "KM k=4", "0.157 / 0.172", "<b>0.250</b> / 0.182"],
      ["<b>Himachal Pradesh</b>", "", "", ""],
      ["Full (26 feat.)", "HDB k=2", "0.000 / 0.296", "0.000 / 0.318"],
      ["Rain + terrain (16)", "KM k=3", "0.320 / 0.395", "0.092 / 0.312"],
      ["Rain response (10)", "KM k=3", "0.251 / 0.395", "0.089 / 0.312"]],
     [0.38, 0.18, 0.22, 0.22],
     "Each cell: groups / elevation bands with the same number of groups. Concurrent window 2001–2020; "
     "out-of-period 2021–2023. KM = K-Means, HDB = HDBSCAN."),
    ("fig", "fig4_validation.png", "Out-of-period (2021–2023) event association of discovered groups and same-k "
            "elevation bands for three feature sets. Higher ε² means flood counts differ more between groups.",
     "fig:val"),
    ("p", "Himachal Pradesh tells the opposite story (Fig. 4). With 149 concurrent and 101 out-of-period events, "
          "elevation bands beat every grouping in both windows. The HDBSCAN split, the best clustering by internal "
          "metrics, carried essentially no event signal (ε² < 0.001). This is a useful reminder that internal "
          "cluster quality and external relevance are different things, and it is why the baseline is always "
          "reported next to the model."),
    ("h2", "Anomalous Catchments"),
    ("p", "In Uttarakhand (full feature set, with the three K-Means groups as peers, 2001–2020), 44 of 322 catchments were flagged by Isolation "
          "Forest: 27 unusual, 13 high and 4 extreme (Fig. 5). LOF flagged only four, and the peer-relative score "
          "flagged 49 at a threshold of 3.59. The detectors agree only partly: the Jaccard overlap of Isolation "
          "Forest and peer flags is 0.29 and the Spearman correlation of their scores 0.51. We read this as the two "
          "methods answering different questions (globally rare versus unusual among peers) rather than as noise. "
          "Himachal Pradesh (two K-Means groups as peers) gave a similar profile, with 51 flagged (31 unusual, 16 high, 4 extreme)."),
    ("fig", "fig5_scores.png", "Distribution of Isolation Forest anomaly scores for 322 Uttarakhand catchments, "
            "coloured by severity. The dashed line is the decision threshold (decision function = 0).", "fig:scores"),
    ("p", "Table IV shows how flagged catchments relate to flood records. In Uttarakhand, flagged catchments had "
          "15% more recorded events per catchment-year than normal ones, in both windows (Mann–Whitney p = 0.026 "
          "concurrent, 0.008 out of period), and the ratio held within elevation bands for all events. For "
          "flash-flood records alone the ratio fell below one once elevation was controlled. In Himachal Pradesh the "
          "all-event ratios were near or below one; only out-of-period flash-flood records showed a modest excess "
          "(1.18, p = 0.038). These effects are small and inconsistent across regions. They do not support using "
          "anomaly flags as a flood-risk indicator, and the system does not present them as one."),
    ("table", "tab:anom", "Event Rate Ratio, Flagged Versus Normal Catchments",
     ["Region", "Window", "Events", "Ratio", "Within band", "p"],
     [["UK", "2001–20", "all", "1.15", "1.11", "0.026"],
      ["UK", "2001–20", "flash", "1.16", "0.92", "0.56"],
      ["UK", "2021–23", "all", "1.15", "1.19", "0.008"],
      ["UK", "2021–23", "flash", "1.14", "0.80", "0.61"],
      ["HP", "2001–20", "all", "1.13", "0.80", "0.093"],
      ["HP", "2001–20", "flash", "0.86", "0.82", "0.051"],
      ["HP", "2021–23", "all", "0.96", "0.91", "0.52"],
      ["HP", "2021–23", "flash", "1.18", "1.16", "0.038"]],
     [0.13, 0.2, 0.15, 0.15, 0.22, 0.15],
     "UK = Uttarakhand (44 flagged / 278 normal), HP = Himachal Pradesh (51 / 335). Within band = mean ratio "
     "inside elevation bands. p from a two-sided Mann–Whitney test."),
    ("h2", "Area-of-Interest Case Study: Tehri Sub-Basin"),
    ("p", "Fig. 6 shows the output for one area of interest, the Tehri sub-basin of the Bhagirathi (7,367 km²). Of its "
          "48 catchments, eight were flagged: four unusual, three high and one extreme. The flagged catchments cluster "
          "in the high north-eastern part of the basin. Inside the area, WorldCover marks 19.05 km² as built-up "
          "(read at 40 m for an area of this size); this is shown as exposure context only, since the map "
          "cannot tell buildings at risk from buildings that are safe."),
    ("fig", "fig7_aoi_map.png", "Tehri sub-basin (green outline) on Esri World Imagery. Flagged catchments are "
            "filled and numbered by anomaly rank (dark red = extreme, red = high, orange = unusual); blue lines are "
            "HydroRIVERS. Inset: position within Uttarakhand. Imagery © Esri, Maxar, Earthstar Geographics.",
     "fig:aoi"),
    ("p", "The extreme catchment (HydroBASINS ID 4120725690) illustrates the explanations (Fig. 7). Compared with its "
          "105 peers it has much lower monsoon soil moisture (0.22 versus a peer median of 0.39 m³/m³; robust "
          "deviation −4.95), lower soil organic carbon (51 versus 91 g/kg), a higher share of rain falling in short "
          "bursts (0.29 versus 0.21) and gentler slopes (23° versus 31°). Two of the four drivers are model-derived "
          "and one comes from a 0.25° reanalysis, so the right response is to check the catchment on the ground or "
          "in finer data, not to act on the flag."),
    ("fig", "fig8_peer.png", "Peer comparison for the extreme catchment 4120725690. Grey bars show the peer "
            "10th–90th (light) and 25th–75th (dark) percentiles, the black tick is the peer median, and the red dot "
            "is the catchment's value.", "fig:peer"),
    ("h2", "A Step Change in the Rainfall Series"),
    ("p", "While building the rainfall layers we noticed that annual CHIRPS totals over Uttarakhand jump between 2008 "
          "and 2010 (Fig. 8). The Pettitt test places the change point at 2010 (p = 1.8 × 10<sup>−3</sup>), with the "
          "region-mean annual total rising from about 826 mm before to about 1,478 mm after, an increase of 79%. "
          "The same pattern is present in the raw files. A shift this abrupt is more consistent with a change in "
          "the inputs to the gridded product than with climate, but we could not cross-check it against the "
          "provider's monthly archive. We did not alter the data. Instead, the report flags the issue, and users can "
          "compare runs for 2001–2010 and 2011–2020 rather than rely on 20-year means that mix the two regimes."),
    ("fig", "fig6_chirps.png", "Area-mean annual CHIRPS v2.0 rainfall over Uttarakhand, 2001–2020. Dashed lines "
            "are the means before and after the Pettitt change point.", "fig:chirps"),

    ("h1", "Discussion"),
    ("p", "The results are mixed, and we think the mix is informative. Where the rainfall regime varies strongly "
          "between neighbouring valleys, as in Uttarakhand, a grouping built from rainfall extremes and response "
          "proxies carried information about later floods beyond what elevation provides. Where a single gradient "
          "dominates, as in Himachal Pradesh, elevation bands were the better summary, and more elaborate groupings "
          "added nothing. A practitioner should therefore read the baseline comparison before the clusters, and the "
          "system is built to put it first."),
    ("p", "Several limitations bound these conclusions. First, the flood records are coarse. Because IFI entries are "
          "matched to whole districts, almost every catchment is credited with at least one event, and counts partly "
          "reflect how many records a district has. Effect sizes are therefore small, and the out-of-period window "
          "covers only three years. Second, there is no discharge, so none of the response features is measured; "
          "the Kirpich and Hack relations are rough transfers from other landscapes. Third, the CHIRPS step change "
          "affects every rainfall feature averaged across 2008–2010. Fourth, ERA5 at 0.25° cannot resolve the "
          "convective cells that cause cloudbursts [@dimri]. Fifth, the selection weights in (2) are a judgement call; "
          "they were fixed in advance, but other reasonable weights would pick other models. Finally, WorldCover "
          "built-up land indicates where people live, not which buildings are at risk."),
    ("p", "These limits also mark the most useful next steps: catchment-level event inventories, even for a few "
          "hundred events; access to gauged discharge for even a handful of small basins to test the proxies; a "
          "second rainfall product to check the CHIRPS shift; and repeated runs over several random seeds."),

    ("h1", "Conclusion"),
    ("p", "HillScope AI shows that a carefully constrained unsupervised pipeline can produce useful, transparent "
          "structure for Himalayan hill catchments from open data alone. Its value lies less in any single cluster "
          "map than in the discipline around it: provenance for every input, model choice without flood data, an "
          "explicit elevation baseline, peer-relative explanations for anomalies, and honest reporting when the "
          "baseline wins. On present evidence the system is suited to screening and to prompting closer "
          "investigation. It is not a forecast, a probability of flooding, or a substitute for field assessment."),
]

ACK = ("This work was carried out as part of the course INT-396 at Lovely Professional University. The author thanks "
       "the providers of HydroSHEDS, Copernicus DEM, CHIRPS, ERA5/ERA5-Land, ESA WorldCover, SoilGrids, geoBoundaries, "
       "the India Flood Inventory and the Dartmouth Flood Observatory for making their data openly available.")

DATA_AVAIL = ("All inputs are public and are re-downloaded by the pipeline; run identifiers for the results in this "
              "paper are b9bdd9fc918f, ed22137caa40 and 3e2027cad5dc. The code is available at "
              "https://github.com/surendra-01-yadav/hillscope-ai.")

REFS = {
    "dimri": "A. P. Dimri <i>et al.</i>, “Cloudbursts in Indian Himalayas: A review,” <i>Earth-Sci. Rev.</i>, vol. 168, pp. 1–23, 2017, doi: 10.1016/j.earscirev.2017.03.006.",
    "gaume": "E. Gaume <i>et al.</i>, “A compilation of data on European flash floods,” <i>J. Hydrol.</i>, vol. 367, no. 1–2, pp. 70–78, 2009, doi: 10.1016/j.jhydrol.2008.12.028.",
    "borga": "M. Borga, E. N. Anagnostou, G. Blöschl, and J.-D. Creutin, “Flash flood forecasting, warning and risk management: The HYDRATE project,” <i>Environ. Sci. Policy</i>, vol. 14, no. 7, pp. 834–844, 2011, doi: 10.1016/j.envsci.2011.05.017.",
    "saharia": "M. Saharia <i>et al.</i>, “India flood inventory: Creation of a multi-source national geospatial database to facilitate comprehensive flood research,” <i>Nat. Hazards</i>, vol. 108, pp. 619–633, 2021, doi: 10.1007/s11069-021-04698-6.",
    "wagener": "T. Wagener, M. Sivapalan, P. Troch, and R. Woods, “Catchment classification and hydrologic similarity,” <i>Geogr. Compass</i>, vol. 1, no. 4, pp. 901–931, 2007, doi: 10.1111/j.1749-8198.2007.00039.x.",
    "sawicz": "K. Sawicz, T. Wagener, M. Sivapalan, P. A. Troch, and G. Carrillo, “Catchment classification: Empirical analysis of hydrologic similarity based on catchment function in the eastern USA,” <i>Hydrol. Earth Syst. Sci.</i>, vol. 15, no. 9, pp. 2895–2911, 2011, doi: 10.5194/hess-15-2895-2011.",
    "ward": "J. H. Ward, Jr., “Hierarchical grouping to optimize an objective function,” <i>J. Amer. Stat. Assoc.</i>, vol. 58, no. 301, pp. 236–244, 1963, doi: 10.1080/01621459.1963.10500845.",
    "ester": "M. Ester, H.-P. Kriegel, J. Sander, and X. Xu, “A density-based algorithm for discovering clusters in large spatial databases with noise,” in <i>Proc. 2nd Int. Conf. Knowl. Discov. Data Min. (KDD)</i>, 1996, pp. 226–231.",
    "campello": "R. J. G. B. Campello, D. Moulavi, and J. Sander, “Density-based clustering based on hierarchical density estimates,” in <i>Proc. PAKDD</i>, LNCS vol. 7819, 2013, pp. 160–172, doi: 10.1007/978-3-642-37456-2_14.",
    "mcinnes": "L. McInnes, J. Healy, and S. Astels, “hdbscan: Hierarchical density based clustering,” <i>J. Open Source Softw.</i>, vol. 2, no. 11, Art. no. 205, 2017, doi: 10.21105/joss.00205.",
    "pedregosa": "F. Pedregosa <i>et al.</i>, “Scikit-learn: Machine learning in Python,” <i>J. Mach. Learn. Res.</i>, vol. 12, pp. 2825–2830, 2011.",
    "rousseeuw": "P. J. Rousseeuw, “Silhouettes: A graphical aid to the interpretation and validation of cluster analysis,” <i>J. Comput. Appl. Math.</i>, vol. 20, pp. 53–65, 1987, doi: 10.1016/0377-0427(87)90125-7.",
    "db": "D. L. Davies and D. W. Bouldin, “A cluster separation measure,” <i>IEEE Trans. Pattern Anal. Mach. Intell.</i>, vol. PAMI-1, no. 2, pp. 224–227, 1979, doi: 10.1109/TPAMI.1979.4766909.",
    "ch": "T. Caliński and J. Harabasz, “A dendrite method for cluster analysis,” <i>Commun. Stat.</i>, vol. 3, no. 1, pp. 1–27, 1974, doi: 10.1080/03610927408827101.",
    "hubert": "L. Hubert and P. Arabie, “Comparing partitions,” <i>J. Classif.</i>, vol. 2, no. 1, pp. 193–218, 1985, doi: 10.1007/BF01908075.",
    "liu": "F. T. Liu, K. M. Ting, and Z.-H. Zhou, “Isolation forest,” in <i>Proc. 8th IEEE Int. Conf. Data Mining (ICDM)</i>, 2008, pp. 413–422, doi: 10.1109/ICDM.2008.17.",
    "breunig": "M. M. Breunig, H.-P. Kriegel, R. T. Ng, and J. Sander, “LOF: Identifying density-based local outliers,” in <i>Proc. ACM SIGMOD Int. Conf. Manage. Data</i>, 2000, pp. 93–104, doi: 10.1145/342009.335388.",
    "lehner": "B. Lehner and G. Grill, “Global river hydrography and network routing: Baseline data and new approaches to study the world's large river systems,” <i>Hydrol. Process.</i>, vol. 27, no. 15, pp. 2171–2186, 2013, doi: 10.1002/hyp.9740.",
    "runfola": "D. Runfola <i>et al.</i>, “geoBoundaries: A global database of political administrative boundaries,” <i>PLOS ONE</i>, vol. 15, no. 4, Art. no. e0231866, 2020, doi: 10.1371/journal.pone.0231866.",
    "copdem": "European Space Agency, “Copernicus Global Digital Elevation Model (GLO-90),” 2022, doi: 10.5270/ESA-c5d3d65.",
    "funk": "C. Funk <i>et al.</i>, “The climate hazards infrared precipitation with stations—A new environmental record for monitoring extremes,” <i>Sci. Data</i>, vol. 2, Art. no. 150066, 2015, doi: 10.1038/sdata.2015.66.",
    "hersbach": "H. Hersbach <i>et al.</i>, “The ERA5 global reanalysis,” <i>Q. J. R. Meteorol. Soc.</i>, vol. 146, no. 730, pp. 1999–2049, 2020, doi: 10.1002/qj.3803.",
    "munoz": "J. Muñoz-Sabater <i>et al.</i>, “ERA5-Land: A state-of-the-art global reanalysis dataset for land applications,” <i>Earth Syst. Sci. Data</i>, vol. 13, no. 9, pp. 4349–4383, 2021, doi: 10.5194/essd-13-4349-2021.",
    "zanaga": "D. Zanaga <i>et al.</i>, “ESA WorldCover 10 m 2021 v200,” Zenodo, 2022, doi: 10.5281/zenodo.7254221.",
    "poggio": "L. Poggio <i>et al.</i>, “SoilGrids 2.0: Producing soil information for the globe with quantified spatial uncertainty,” <i>SOIL</i>, vol. 7, no. 1, pp. 217–240, 2021, doi: 10.5194/soil-7-217-2021.",
    "dfo": "G. R. Brakenridge, “Global Active Archive of Large Flood Events,” Dartmouth Flood Observatory, Univ. Colorado, Boulder, CO, USA. [Online]. Available: https://floodobservatory.colorado.edu/ (accessed Nov. 23, 2026).",
    "melton": "M. A. Melton, “The geomorphic and paleoclimatic significance of alluvial deposits in southern Arizona,” <i>J. Geol.</i>, vol. 73, no. 1, pp. 1–38, 1965, doi: 10.1086/627044.",
    "oliver": "J. E. Oliver, “Monthly precipitation distribution: A comparative index,” <i>Prof. Geogr.</i>, vol. 32, no. 3, pp. 300–309, 1980, doi: 10.1111/j.0033-0124.1980.00300.x.",
    "hack": "J. T. Hack, “Studies of longitudinal stream profiles in Virginia and Maryland,” U.S. Geol. Surv., Prof. Paper 294-B, 1957, doi: 10.3133/pp294B.",
    "kirpich": "Z. P. Kirpich, “Time of concentration of small agricultural watersheds,” <i>Civil Eng.</i>, vol. 10, no. 6, p. 362, 1940.",
    "pettitt": "A. N. Pettitt, “A non-parametric approach to the change-point problem,” <i>J. R. Stat. Soc. C (Appl. Stat.)</i>, vol. 28, no. 2, pp. 126–135, 1979, doi: 10.2307/2346729.",
}
