# 13. Phase 4 SpatioOcean Machine Learning & Probability Audit

> **Model Identifier:** `Phase4_SpatioOcean_v1`  
> **Run ID:** `p4_20261125T213628Z_0453e792`  
> **Artifacts Directory:** `backend/app/ml/artifacts/`  
> **Primary Pipeline:** `ml/models/phase4_pipeline.py` & `ml/evaluation/phase4_probability_audit.py`

---

## 13.1 Scientific Mandate & Non-Catch Disclaimer

MatsyaAI's Phase 4 model replaces the single-stage Phase 3 XGBoost baseline with a **two-stage, spatially aware, ocean-grounded architecture** covering **97 coastal and offshore `0.25° × 0.25°` cells** along the Maharashtra shelf (`15.625°N–20.125°N`, `72.125°E–73.875°E`).

> **Strict Scientific Disclaimer:**  
> `Phase4_SpatioOcean_v1` predicts **next-calendar-day apparent fishing activity (`> 1.0` fishing hours)** derived from historical Global Fishing Watch (GFW) v3 AIS vessel-tracking effort combined with physical and biological oceanographic cues. It does **NOT** predict fish presence, biomass, species abundance, or guaranteed catch. Maritime safety governance is decoupled and determined independently by **SafetyGate**.

---

## 13.2 Multi-Year Dataset & Temporal Validation Split

Unlike single-year or random K-fold splits (which suffer severe autocorrelation leakage across adjacent days and neighbouring cells), Phase 4 enforces a strict **multi-year chronological full-test-year split**:

| Partition | Date Range | Samples | Role |
|---|---|---:|---|
| **Training (`Stage 2`)** | `2020-01-15` to `2023-03-17` | `96,224` | Expanding-window 6-fold OOF habitat generation & Stage 2 fitting |
| **Validation** | `2023-03-18` to `2023-12-31` | `28,033` (`1,288` pos, `26,745` neg; prevalence `4.59%`) | Platt calibration fitting & threshold selection (`0.23` daily / `0.12` seasonal) |
| **Holdout Test** | `2024-01-01` to `2024-12-30` | `35,405` (`2,165` pos, `33,240` neg; prevalence `6.11%`) | Strictly unseen full-year operational evaluation |
| **Total Corpus** | `2020-01-15` to `2024-12-30` | `175,764` across `97` unique cells | 5-year causal panel |

### Oceanographic Feature Coverage

| Feature | Non-Null Coverage | Physical Meaning |
|---|---:|---|
| `depth_m` | `100.00%` | 30 arc-sec bathymetry depth below sea level (m) |
| `seabed_slope` | `100.00%` | Local bathymetric shelf-break gradient |
| `sst` | `92.47%` | Sea Surface Temperature (°C) |
| `sst_spatial_gradient` | `92.47%` | Thermal front magnitude (`\|∇SST\|`) |
| `chl_a_lag14_mean` | `87.08%` | 14-day trailing Chlorophyll-a primary productivity mean |
| `current_convergence_proxy` | `58.97%` | Surface current convergence / front proxy |
| `chl_a` (same-day raw) | `10.53%` | Instantaneous Chlorophyll-a (cloud-occluded during monsoon) |

---

## 13.3 Two-Stage SpatioOcean Architecture

```mermaid
flowchart TD
    A["Ocean & Bathymetry Features (32 feats, zero AIS)"] --> B["Stage 1: XGBClassifier (Habitat Suitability)"]
    B --> C["6-Fold Expanding-Window OOF Score (2020-2023)"]
    C --> D["habitat_suitability_score"]
    E["Causal AIS Lags (1d, 2d, 3d, 7d, 14d + Regional)"] --> F["Stage 2: XGBClassifier (50 feats Operational)"]
    G["1-Ring & 2-Ring Spatial Neighbor Effort"] --> F
    H["Marine Weather, Currents & Calendar Harmonics"] --> F
    D --> F
    F --> I{"Prediction Mode"}
    I -->|"Daily Operational"| J["Daily Platt Calibrator (slope=1.0005, int=-2.4474, thr=0.23)"]
    I -->|"Seasonal Climatology"| K["Seasonal Platt Calibrator (slope=0.5171, int=-2.8197, thr=0.12)"]
    J --> L["Calibrated Probability P(activity > 1h)"]
    K --> L
    L --> M["SafetyGate (Independent IMD / Open-Meteo Layer)"]
```

### Expanding-Window Stage 1 OOF Folds (Leakage Audit: `PASS`)

To guarantee zero future-information leakage when feeding `habitat_suitability_score` into Stage 2, Stage 1 predictions on the training period are generated exclusively via **6 expanding-window chronological folds**:

| Fold | Train Window | Prediction Window | `n_train` | `n_pred` | `train_pos` |
|---:|---|---|---:|---:|---:|
| 1 | `2020-01-15` → `2020-06-28` | `2020-06-29` → `2020-12-11` | `16,102` | `16,102` | `1,146` |
| 2 | `2020-01-15` → `2020-12-11` | `2020-12-12` → `2021-05-26` | `32,204` | `16,102` | `2,748` |
| 3 | `2020-01-15` → `2021-05-26` | `2021-05-27` → `2021-11-07` | `48,306` | `16,005` | `4,380` |
| 4 | `2020-01-15` → `2021-11-07` | `2021-11-08` → `2022-04-21` | `64,311` | `16,005` | `5,243` |
| 5 | `2020-01-15` → `2022-04-21` | `2022-04-22` → `2022-10-03` | `80,316` | `16,005` | `7,510` |
| 6 | `2020-01-15` → `2022-10-03` | `2022-10-04` → `2023-03-17` | `96,321` | `16,005` | `8,312` |

Both **Stage 1 Purity** (`n_features = 32`, zero AIS inputs) and **Provenance Checks** pass with status `PASS`.

---

## 13.4 Complete Feature Specifications

### Stage 1 Habitat Suitability Features (32 Features — Pure Ocean, Static & Temporal)

| # | Feature Name | Category | Notes |
|---:|---|---|---|
| 1 | `sst` | Ocean Thermal | Sea surface temperature (°C) |
| 2 | `sst_spatial_gradient` | Ocean Thermal | Thermal front intensity |
| 3 | `chl_a` | Ocean Bio | Daily Chlorophyll-a concentration |
| 4 | `chl_a_lag3_mean` | Ocean Bio | 3-day trailing Chlorophyll-a |
| 5 | `chl_a_lag7_mean` | Ocean Bio | 7-day trailing Chlorophyll-a |
| 6 | `chl_a_lag14_mean` | Ocean Bio | 14-day trailing Chlorophyll-a (cloud-resilient) |
| 7 | `chl_a_anomaly` | Ocean Bio | Deviation from local baseline |
| 8 | `depth_m` | Bathymetry | Water column depth (m) |
| 9 | `seabed_slope` | Bathymetry | Shelf-break terrain steepness |
| 10 | `sst_isna` | Missingness Flag | Explicit missing-data indicator |
| 11 | `sst_spatial_gradient_isna` | Missingness Flag | Explicit missing-data indicator |
| 12 | `chl_a_isna` | Missingness Flag | Explicit missing-data indicator |
| 13 | `chl_a_lag14_isna` | Missingness Flag | Explicit missing-data indicator |
| 14 | `depth_m_isna` | Missingness Flag | Explicit missing-data indicator |
| 15 | `wave_height` | Sea State | Significant wave height (m) |
| 16 | `wave_period` | Sea State | Mean wave period (s) |
| 17 | `wave_direction_sin` | Sea State | Cyclical wave direction sine |
| 18 | `wave_direction_cos` | Sea State | Cyclical wave direction cosine |
| 19 | `swell_wave_height` | Sea State | Swell wave height (m) |
| 20 | `ocean_current_velocity` | Dynamics | Surface current velocity magnitude |
| 21 | `wind_speed` | Atmosphere | 10 m wind speed |
| 22 | `wind_speed_isna` | Missingness Flag | Explicit missing-data indicator |
| 23 | `current_convergence_proxy` | Dynamics | Current convergence front metric |
| 24 | `latitude` | Geography | Cell center latitude (°N) |
| 25 | `longitude` | Geography | Cell center longitude (°E) |
| 26 | `distance_to_coast_km` | Geography | Distance from Maharashtra shoreline (km) |
| 27 | `is_coastal` | Geography | Nearshore indicator flag |
| 28 | `day_of_year` | Calendar | Ordinal day (1..366) |
| 29 | `month` | Calendar | Calendar month (1..12) |
| 30 | `day_of_week` | Calendar | Day of week (0..6) |
| 31 | `sin_day_of_year` | Calendar | Annual harmonic sine |
| 32 | `cos_day_of_year` | Calendar | Annual harmonic cosine |

### Stage 2 Operational Model Features (50 Features)

Stage 2 retains all **31 non-redundant environment/geography/calendar features** above (`depth_m` through `cos_day_of_year` plus `sst`, `chl_a`, sea state, and missingness flags) and adds **19 causal spatiotemporal activity features**:

| Group | Features Added to Stage 2 | Purpose |
|---|---|---|
| **Stage 1 Fusion (1)** | `habitat_suitability_score` | Pure ocean suitability prior (out-of-fold) |
| **Self Causal AIS Lags (10)** | `fishing_hours_recent`, `fishing_hours_lag_1`, `fishing_hours_lag_2`, `fishing_hours_lag_3`, `fishing_hours_7d_mean`, `fishing_hours_7d_max`, `fishing_hours_7d_std`, `fishing_hours_7d_pos_freq`, `fishing_hours_14d_mean`, `regional_fishing_hours_T` | Short/medium trailing fishing effort persistence strictly up to date `T` |
| **Spatial Neighbor Effort (7)** | `nbr_1ring_fishing_mean`, `nbr_1ring_fishing_max`, `nbr_1ring_active_count`, `nbr_1ring_fishing_7d_mean`, `nbr_1ring_fishing_7d_max`, `nbr_1ring_active_7d_count`, `nbr_2ring_fishing_mean` | Adjacent 1-ring (`0.25°`) & 2-ring (`0.50°`) fleet movement context |

---

## 13.5 Validation & Holdout Test Performance (2023–2024)

| Metric | Validation (`2023`, `n=28,033`) | Holdout Test (`2024`, `n=35,405`) |
|---|---:|---:|
| **PR-AUC** | `0.4302` | **`0.5444`** |
| **ROC-AUC** | `0.9160` | **`0.9254`** |
| **Precision (`thr=0.23`)** | `0.4569` | **`0.5072`** |
| **Recall (`thr=0.23`)** | `0.4689` | **`0.5561`** |
| **F1 Score (`thr=0.23`)** | `0.4628` | **`0.5305`** |
| **Brier Score** | `0.0329` | **`0.0387`** |
| **Expected Calibration Error (ECE)** | `0.004245` | **`0.006678`** |
| **Prevalence** | `4.59%` | `6.11%` |

### 2024 Holdout Test Confusion Matrix (`thr = 0.23`)

| | Predicted Inactive (`0`) | Predicted Active (`1`) | Row Total |
|---|---:|---:|---:|
| **Actual Inactive (`0`)** | `32,070` (TN) | `1,170` (FP) | `33,240` |
| **Actual Active (`1`)** | `961` (FN) | `1,204` (TP) | `2,165` |
| **Column Total** | `33,031` | `2,374` | `35,405` |

### Top-K Ranking Utility (`Precision@K`)

| K (Top Ranked Cells) | Val `2023` (All Days) | Val `2023` (Active Days) | Test `2024` (All Days) | Test `2024` (Active Days) |
|---|---:|---:|---:|---:|
| **P@5** | `27.54%` | `39.41%` | **`38.25%`** | **`50.04%`** |
| **P@10** | `22.73%` | `32.52%` | **`30.66%`** | **`40.11%`** |
| **P@15** | `18.75%` | `26.83%` | **`25.81%`** | **`33.76%`** |
| **P@20** | `16.00%` | `22.90%` | **`22.37%`** | **`29.27%`** |

### Holdout Test (`2024`) 7-Bin Probability Reliability Table

| Probability Bin | Count | Mean Predicted | Observed Rate | Calibration Gap |
|---|---:|---:|---:|---:|
| `[0.00, 0.05)` | `28,125` | `0.011545` | `0.010631` | `+0.000914` |
| `[0.05, 0.15)` | `3,882` | `0.083558` | `0.110768` | `-0.027210` |
| `[0.15, 0.30)` | `1,548` | `0.212229` | `0.251292` | `-0.039063` |
| `[0.30, 0.44)` | `643` | `0.363328` | `0.398134` | `-0.034806` |
| `[0.44, 0.60)` | `533` | `0.519276` | `0.534709` | `-0.015433` |
| `[0.60, 0.80)` | `477` | `0.683128` | `0.691824` | `-0.008696` |
| `[0.80, 1.00]` | `197` | `0.843327` | `0.893401` | `-0.050074` |

---

## 13.6 Dual Platt Calibration & Double-Calibration Audit

Because live GFW AIS feeds carry inherent latency (when serving historical seasonal climatology rather than yesterday's real-time AIS), applying the daily calibrator to stale seasonal priors can distort output variance. Phase 4 maintains **two separate post-hoc Platt calibrators** parameterized as:

$$P_{\text{cal}}(y=1 \mid z) = \frac{1}{1 + \exp(-(a \cdot z + b))}$$

| Calibrator | Slope ($a$) | Intercept ($b$) | Source Prior | Operational Threshold |
|---|---:|---:|---:|---:|
| **Daily Operational (`phase4_calibrator.joblib`)** | `1.000473` | `-2.447351` | `0.045946` | `0.23` |
| **Seasonal Climatology (`phase4_seasonal_calibrator.joblib`)** | `0.517074` | `-2.819718` | `0.045946` | `0.12` |

### Double-Calibration Integrity Check (`phase4_probability_audit.json`)
- **Single-pass seasonal mean:** `0.050209`
- **Double-pass seasonal mean (buggy pattern):** `0.011226` (severe artificial suppression)
- **Live pipeline matches single-pass:** `true` (`live_max_abs_diff_vs_single_pass = 0.0`, `live_max_abs_diff_vs_double_pass = 0.2688`).
- **Latest snapshot distribution (`2024-11-25` anchor, `97` cells):** Mean `8.20%`, median `6.72%`, min `0.43%`, max `28.23%`, `p90 = 15.38%`, `p95 = 16.10%`, `26` cells `>= 12%` threshold, Spearman correlation with habitat score `0.7996` (Pearson `0.6898`).

---

## 13.7 Persistence Shift Analysis: Phase 3 vs. Phase 4

A major scientific goal of Phase 4 was reducing over-reliance on raw self-cell AIS persistence:

| Signal Group Share | Phase 3 Baseline | Phase 4 Stage 2 | Shift |
|---|---:|---:|---:|
| **Self AIS Persistence** | `95.26%` | `78.86%` | `-16.40 pts` |
| **Spatial Neighbor AIS (1/2-ring)** | `0.00%` | `9.02%` | `+9.02 pts` |
| **Stage 1 Habitat Score** | `0.00%` | `1.30%` | `+1.30 pts` |
| **Direct Ocean & Bathymetry** | `0.00%` | `6.49%` | `+6.49 pts` |
| **Total Non-AIS Signal Share** | `4.74%` | `12.12%` | **`+7.38 pts`** |

Compared to the uncalibrated Stage 1 pure-ocean baseline (`2023` val ROC-AUC `0.8159`, PR-AUC `0.1496`, ECE `0.2734`), combining habitat suitability with calibrated spatial-temporal dynamics reduces calibration error by **~64×** (`0.2734 → 0.004245`) and nearly triples precision-recall area (`0.1496 → 0.4302` val / `0.5444` test).
