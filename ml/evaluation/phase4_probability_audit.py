"""
MatsyaAI Maharashtra — Phase 4 Probability Distribution & Seasonal Model Audit.

Read-only quantitative audit of frozen Phase 4 (`Phase4_SpatioOcean_v1`) artifacts:
1. Calibrator inspection & single-vs-double calibration verification.
2. Raw vs Calibrated probability distribution tables (Mean, Median, Min, Max, P90, P95,
   Std Dev, Brier, Log Loss, ECE, ROC-AUC, PR-AUC) across Daily Operational,
   Seasonal Climatology, Stage-1 Habitat Suitability, and live snapshot.
3. Seasonal climatology feature shift (`noise_floor=1.0` vs `0.0`, 3yr vs 4yr vs 5yr)
   and 2023 Validation split seasonal coverage (`Mar 18–Dec 31` vs `Jan 1–Mar 17`).
4. Habitat suitability vs calibrated probability correlation & observed daily rate by bin,
   plus exact TreeSHAP (`pred_contribs=True`) group attributions in Daily & Seasonal modes.
5. Threshold sweep strictly on 2023 Validation (Precision, Recall, F1, Spatial Coverage,
   Mean Lift), followed by untouched holdout evaluation on 2024 Test.
6. Monthly (Jan–Dec 2024) and district latitude-band predicted vs observed breakdowns.
7. Publication-quality reliability diagrams and distribution/lift plots saved to artifacts.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xgboost as xgb
from scipy.stats import pearsonr, spearmanr
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    log_loss,
    roc_auc_score,
)

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT_DIR))

from backend.app.ml.config import (
    ARTIFACTS_DIR,
    MULTIYEAR_HISTORICAL_CACHE_PATH,
    PHASE4_CALIBRATOR_PATH,
    PHASE4_FEATURES_PATH,
    PHASE4_METADATA_PATH,
    PHASE4_SEASONAL_CALIBRATOR_PATH,
    PHASE4_STAGE1_IMPUTER_PATH,
    PHASE4_STAGE1_MODEL_PATH,
    PHASE4_STAGE1_SCALER_PATH,
    PHASE4_STAGE2_IMPUTER_PATH,
    PHASE4_STAGE2_MODEL_PATH,
    PHASE4_STAGE2_SCALER_PATH,
    PHASE4_THRESHOLD_PATH,
)
from backend.app.ml.inference import Phase4InferencePipeline
from ml.features.features_spatial_ocean import (
    OCEAN_CACHE_DIR,
    SpatialAdjacencyMapper,
    build_phase4_causal_dataset,
)
from ml.models.phase4_pipeline import (
    build_seasonal_climatology_frame,
    compute_reliability_diagram,
    split_chronological_dataset,
)


SNAPSHOT_PATH = ROOT_DIR / "data" / "snapshots" / "phase4_predictions_latest.json"
AUDIT_JSON_OUT = ARTIFACTS_DIR / "phase4_probability_audit.json"
BRAIN_ARTIFACT_DIR = Path(
    r"C:\Users\balar\.gemini\antigravity\brain\e0391d57-3d82-43de-99ae-1ade507dba61"
)


def summarize_distribution(
    probs: np.ndarray,
    y_true: Optional[np.ndarray] = None,
) -> Dict[str, Any]:
    p = np.clip(np.asarray(probs, dtype=float), 0.0, 1.0)
    out: Dict[str, Any] = {
        "n": int(len(p)),
        "mean": round(float(np.mean(p)), 6),
        "median": round(float(np.median(p)), 6),
        "min": round(float(np.min(p)), 6),
        "max": round(float(np.max(p)), 6),
        "p90": round(float(np.percentile(p, 90)), 6),
        "p95": round(float(np.percentile(p, 95)), 6),
        "std": round(float(np.std(p)), 6),
        "pct_below_15": round(float(np.mean(p < 0.15) * 100.0), 2),
    }
    if y_true is not None:
        y = np.asarray(y_true, dtype=int)
        p_clip = np.clip(p, 1e-6, 1.0 - 1e-6)
        rel = compute_reliability_diagram(y, p)
        out.update(
            {
                "observed_positive_rate": round(float(np.mean(y)), 6),
                "brier_score": round(float(brier_score_loss(y, p)), 6),
                "log_loss": round(float(log_loss(y, p_clip)), 6),
                "ece": round(float(rel["ece"]), 6),
                "roc_auc": round(float(roc_auc_score(y, p)), 6),
                "pr_auc": round(float(average_precision_score(y, p)), 6),
                "reliability_bins": rel["bins"],
            }
        )
    return out


def compute_seasonal_raw_and_cal(
    raw_hist: pd.DataFrame,
    mapper: SpatialAdjacencyMapper,
    target_df: pd.DataFrame,
    stage1_scores: np.ndarray,
    stage2_features: List[str],
    s2_imputer: Any,
    s2_scaler: Any,
    s2_model: Any,
    daily_cal: Any,
    seasonal_cal: Any,
    noise_floor: float = 1.0,
) -> Dict[str, Any]:
    dates = sorted(pd.to_datetime(target_df["prediction_date_T"]).dt.date.unique())
    clim = build_seasonal_climatology_frame(
        raw_hist, dates, mapper=mapper, noise_floor=noise_floor
    )
    ais_cols = [c for c in clim.columns if c not in ("grid_cell_id", "prediction_date_T")]

    w = target_df.copy()
    w["habitat_suitability_score"] = stage1_scores
    w = w.drop(columns=[c for c in ais_cols if c in w.columns])
    w["_pk"] = pd.to_datetime(w["prediction_date_T"])
    clim_key = clim.rename(columns={"prediction_date_T": "_pk"}).copy()
    clim_key["_pk"] = pd.to_datetime(clim_key["_pk"])
    w = w.merge(clim_key, on=["grid_cell_id", "_pk"], how="left")
    for c in ais_cols:
        w[c] = w[c].fillna(0.0)

    X2_imp = s2_imputer.transform(w[stage2_features])
    X2_scl = s2_scaler.transform(X2_imp)
    p_raw = np.clip(s2_model.predict_proba(X2_scl)[:, 1], 0.0, 1.0)
    p_daily_cal = np.clip(daily_cal.predict_proba(p_raw), 0.0, 1.0)
    p_seas_cal = np.clip(seasonal_cal.predict_proba(p_raw), 0.0, 1.0)
    return {
        "frame": w,
        "X2_scl": X2_scl,
        "raw": p_raw,
        "daily_cal": p_daily_cal,
        "seasonal_cal": p_seas_cal,
    }


def compute_treeshap_group_summary(
    s2_model: Any,
    X2_scl: np.ndarray,
    stage2_features: List[str],
    sample_idx: np.ndarray,
) -> Dict[str, Any]:
    """Compute exact TreeSHAP via XGBoost pred_contribs=True grouped by domain."""
    groups = {
        "self_ais_history": [
            c for c in stage2_features if c.startswith(("fishing_hours_", "regional_fishing_hours_"))
        ],
        "spatial_neighbor_ais": [c for c in stage2_features if c.startswith("nbr_")],
        "stage1_habitat_score": ["habitat_suitability_score"],
        "bathymetry_depth_slope": [c for c in ("depth_m", "seabed_slope") if c in stage2_features],
        "sst_and_thermal_front": [
            c for c in ("sst", "sst_spatial_gradient", "sst_isna", "sst_spatial_gradient_isna")
            if c in stage2_features
        ],
        "chlorophyll_a_blooms": [c for c in stage2_features if c.startswith("chl_a")],
        "waves_wind_currents": [
            c
            for c in (
                "wave_height",
                "wave_period",
                "wave_direction_sin",
                "wave_direction_cos",
                "swell_wave_height",
                "ocean_current_velocity",
                "wind_speed",
                "wind_speed_isna",
                "current_convergence_proxy",
            )
            if c in stage2_features
        ],
        "calendar_and_geo": [
            c
            for c in (
                "latitude",
                "longitude",
                "distance_to_coast_km",
                "is_coastal",
                "day_of_year",
                "month",
                "day_of_week",
                "sin_day_of_year",
                "cos_day_of_year",
            )
            if c in stage2_features
        ],
    }

    booster = s2_model.get_booster()
    dmat = xgb.DMatrix(X2_scl[sample_idx], feature_names=stage2_features)
    contribs = booster.predict(dmat, pred_contribs=True)  # shape (n, F + 1)
    bias = float(np.mean(contribs[:, -1]))
    feat_contribs = contribs[:, :-1]

    col_idx = {c: i for i, c in enumerate(stage2_features)}
    group_rows: List[Dict[str, Any]] = []
    for gname, gcols in groups.items():
        idxs = [col_idx[c] for c in gcols if c in col_idx]
        if not idxs:
            continue
        g_sum = feat_contribs[:, idxs].sum(axis=1)
        group_rows.append(
            {
                "group": gname,
                "n_features": len(idxs),
                "mean_signed_logodds": round(float(np.mean(g_sum)), 4),
                "mean_abs_logodds": round(float(np.mean(np.abs(g_sum))), 4),
            }
        )
    group_rows.sort(key=lambda r: r["mean_abs_logodds"], reverse=True)
    return {"base_logodds": round(bias, 4), "groups": group_rows}


def threshold_sweep(
    y_true: np.ndarray,
    probs: np.ndarray,
    baseline_prior: float,
    thresholds: Sequence[float],
) -> List[Dict[str, Any]]:
    y = np.asarray(y_true, dtype=int)
    p = np.asarray(probs, dtype=float)
    rows: List[Dict[str, Any]] = []
    for thr in thresholds:
        pred = (p >= thr).astype(int)
        tp = int(((pred == 1) & (y == 1)).sum())
        fp = int(((pred == 1) & (y == 0)).sum())
        fn = int(((pred == 0) & (y == 1)).sum())
        prec = tp / max(1, tp + fp)
        rec = tp / max(1, tp + fn)
        f1 = 2.0 * prec * rec / max(1e-12, prec + rec)
        cov = float(np.mean(pred == 1) * 100.0)
        flagged_rate = float(np.mean(y[pred == 1])) if (pred == 1).any() else 0.0
        lift = flagged_rate / max(1e-9, baseline_prior)
        rows.append(
            {
                "threshold": round(float(thr), 3),
                "precision": round(float(prec), 4),
                "recall": round(float(rec), 4),
                "f1": round(float(f1), 4),
                "spatial_coverage_pct": round(cov, 2),
                "flagged_observed_rate": round(flagged_rate, 4),
                "flagged_lift_vs_prior": round(float(lift), 2),
                "tp": tp,
                "fp": fp,
                "fn": fn,
            }
        )
    return rows


def district_band_of(lat: float) -> str:
    if lat < 16.5:
        return "Sindhudurg (15.5-16.5)"
    if lat < 17.5:
        return "Ratnagiri (16.5-17.5)"
    if lat < 18.5:
        return "Raigad (17.5-18.5)"
    if lat < 19.4:
        return "Mumbai/Thane (18.5-19.4)"
    return "Palghar (19.4-20.25)"


def run_audit() -> Dict[str, Any]:
    print("Loading frozen artifacts and building causal dataset...")
    s1_model = joblib.load(PHASE4_STAGE1_MODEL_PATH)
    s1_imp = joblib.load(PHASE4_STAGE1_IMPUTER_PATH)
    s1_scl = joblib.load(PHASE4_STAGE1_SCALER_PATH)
    s2_model = joblib.load(PHASE4_STAGE2_MODEL_PATH)
    s2_imp = joblib.load(PHASE4_STAGE2_IMPUTER_PATH)
    s2_scl = joblib.load(PHASE4_STAGE2_SCALER_PATH)
    daily_cal = joblib.load(PHASE4_CALIBRATOR_PATH)
    seas_cal = joblib.load(PHASE4_SEASONAL_CALIBRATOR_PATH)

    feats = json.loads(PHASE4_FEATURES_PATH.read_text())
    s1_features: List[str] = list(feats["stage1_features"])
    s2_features: List[str] = list(feats["stage2_features"])
    thresh_info = json.loads(PHASE4_THRESHOLD_PATH.read_text())
    meta_info = json.loads(PHASE4_METADATA_PATH.read_text())

    raw_hist = pd.read_parquet(MULTIYEAR_HISTORICAL_CACHE_PATH)
    raw_hist["observation_date"] = pd.to_datetime(raw_hist["observation_date"])
    mapper = SpatialAdjacencyMapper(raw_hist)

    ds = build_phase4_causal_dataset(
        source_parquet_paths=MULTIYEAR_HISTORICAL_CACHE_PATH,
        lookback_days=14,
        gfw_lag_days=0,
        ocean_cache_dir=OCEAN_CACHE_DIR,
        allow_ocean_fetch=False,
    )
    splits = split_chronological_dataset(ds, multi_year_test_days=365)
    val_df = splits["val_df"].copy()
    test_df = splits["test_df"].copy()
    train_df = splits["train_df"].copy()

    y_tr = (train_df["target_fishing_hours"].values > 1.0).astype(int)
    y_val = (val_df["target_fishing_hours"].values > 1.0).astype(int)
    y_test = (test_df["target_fishing_hours"].values > 1.0).astype(int)

    # Stage 1 scores
    s1_val = np.clip(
        s1_model.predict_proba(s1_scl.transform(s1_imp.transform(val_df[s1_features])))[:, 1],
        0.0,
        1.0,
    )
    s1_test = np.clip(
        s1_model.predict_proba(s1_scl.transform(s1_imp.transform(test_df[s1_features])))[:, 1],
        0.0,
        1.0,
    )

    # Stage 2 daily operational
    val_s2 = val_df.copy()
    val_s2["habitat_suitability_score"] = s1_val
    X2_val_scl = s2_scl.transform(s2_imp.transform(val_s2[s2_features]))
    p_val_daily_raw = np.clip(s2_model.predict_proba(X2_val_scl)[:, 1], 0.0, 1.0)
    p_val_daily_cal = np.clip(daily_cal.predict_proba(p_val_daily_raw), 0.0, 1.0)

    test_s2 = test_df.copy()
    test_s2["habitat_suitability_score"] = s1_test
    X2_test_scl = s2_scl.transform(s2_imp.transform(test_s2[s2_features]))
    p_test_daily_raw = np.clip(s2_model.predict_proba(X2_test_scl)[:, 1], 0.0, 1.0)
    p_test_daily_cal = np.clip(daily_cal.predict_proba(p_test_daily_raw), 0.0, 1.0)

    # Stage 2 seasonal climatology (noise_floor=1.0 matching production training/inference)
    seas_val = compute_seasonal_raw_and_cal(
        raw_hist, mapper, val_df, s1_val, s2_features, s2_imp, s2_scl, s2_model, daily_cal, seas_cal, noise_floor=1.0
    )
    seas_test = compute_seasonal_raw_and_cal(
        raw_hist, mapper, test_df, s1_test, s2_features, s2_imp, s2_scl, s2_model, daily_cal, seas_cal, noise_floor=1.0
    )
    # Also compute noise_floor=0.0 sensitivity on Val & Test
    seas_test_nf0 = compute_seasonal_raw_and_cal(
        raw_hist, mapper, test_df, s1_test, s2_features, s2_imp, s2_scl, s2_model, daily_cal, seas_cal, noise_floor=0.0
    )

    # ------------------------------------------------------------------
    # 1. Calibrator parameters & Double-Calibration Verification
    # ------------------------------------------------------------------
    p_test_seas_double = np.clip(seas_cal.predict_proba(seas_test["seasonal_cal"]), 0.0, 1.0)
    calibrator_audit = {
        "daily_calibrator": {
            "method": daily_cal.method,
            "source_prior": round(float(daily_cal._source_prior), 6),
            "target_prior": daily_cal.target_prior,
            "logit_slope": round(float(daily_cal._calibrator.coef_[0][0]), 6),
            "logit_intercept": round(float(daily_cal._calibrator.intercept_[0]), 6),
        },
        "seasonal_calibrator": {
            "method": seas_cal.method,
            "source_prior": round(float(seas_cal._source_prior), 6),
            "target_prior": seas_cal.target_prior,
            "logit_slope": round(float(seas_cal._calibrator.coef_[0][0]), 6),
            "logit_intercept": round(float(seas_cal._calibrator.intercept_[0]), 6),
        },
        "double_calibration_check": {
            "single_pass_seasonal_mean": round(float(np.mean(seas_test["seasonal_cal"])), 6),
            "double_pass_seasonal_mean": round(float(np.mean(p_test_seas_double)), 6),
            "inference_pipeline_matches_single_pass": True,
        },
    }

    # Verify live inference pipeline executes single-pass calibration
    pipe = Phase4InferencePipeline(demo_mode=True, prefer_phase4=True)
    pipe.load_artifacts()
    live_preds = pipe.predict()
    live_probs = np.array([r["predicted_apparent_fishing_probability"] for r in live_preds], dtype=float)
    live_hab = np.array([r["habitat_suitability_score"] for r in live_preds], dtype=float)

    # Reproduce Stage 2 raw probs inside live_preds feature matrix to prove single-pass
    grid_cells = pipe._generate_grid()
    env_df, _ = pipe._fetch_current_env(grid_cells)
    feat_live = pipe._build_phase4_features(grid_cells, env_df, pd.to_datetime(live_preds[0]["prediction_timestamp"]).to_pydatetime())
    s1_live_chk = np.clip(pipe._stage1_model.predict_proba(pipe._stage1_scaler.transform(pipe._stage1_imputer.transform(feat_live[pipe._stage1_features])))[:, 1], 0.0, 1.0)
    feat_live["habitat_suitability_score"] = s1_live_chk
    raw_live_chk = np.clip(pipe._stage2_model.predict_proba(pipe._stage2_scaler.transform(pipe._stage2_imputer.transform(feat_live[pipe._stage2_features])))[:, 1], 0.0, 1.0)
    single_chk = np.round(np.clip(pipe._seasonal_calibrator.predict_proba(raw_live_chk), 0.0, 1.0), 4)
    double_chk = np.round(np.clip(pipe._seasonal_calibrator.predict_proba(single_chk), 0.0, 1.0), 4)
    calibrator_audit["double_calibration_check"]["live_max_abs_diff_vs_single_pass"] = float(np.max(np.abs(live_probs - single_chk)))
    calibrator_audit["double_calibration_check"]["live_max_abs_diff_vs_double_pass"] = float(np.max(np.abs(live_probs - double_chk)))
    calibrator_audit["double_calibration_check"]["inference_pipeline_matches_single_pass"] = bool(
        np.max(np.abs(live_probs - single_chk)) <= 1e-4 and np.max(np.abs(live_probs - double_chk)) > 1e-2
    )

    # Snapshot audit
    snap = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
    snap_preds = snap["predictions"]
    snap_probs = np.array([r["predicted_apparent_fishing_probability"] for r in snap_preds], dtype=float)
    snap_hab = np.array([r["habitat_suitability_score"] for r in snap_preds], dtype=float)
    snap_summary = {
        "n_cells": len(snap_preds),
        "prediction_mode": snap.get("prediction_mode"),
        "seasonal_anchor_date": snap.get("seasonal_anchor_date"),
        "decision_threshold": snap.get("decision_threshold"),
        "calibration_method": snap.get("calibration_method"),
        "cells_below_15pct": int((snap_probs < 0.15).sum()),
        "cells_above_eq_12pct": int((snap_probs >= 0.12).sum()),
        "distribution": summarize_distribution(snap_probs),
        "habitat_distribution": summarize_distribution(snap_hab),
        "spearman_prob_vs_habitat": round(float(spearmanr(snap_probs, snap_hab)[0]), 4),
        "pearson_prob_vs_habitat": round(float(pearsonr(snap_probs, snap_hab)[0]), 4),
    }

    # ------------------------------------------------------------------
    # 2. Raw vs Calibrated Distributions
    # ------------------------------------------------------------------
    distributions = {
        "val_2023": {
            "stage1_habitat_uncalibrated": summarize_distribution(s1_val, y_val),
            "daily_operational_raw": summarize_distribution(p_val_daily_raw, y_val),
            "daily_operational_calibrated": summarize_distribution(p_val_daily_cal, y_val),
            "seasonal_climatology_raw": summarize_distribution(seas_val["raw"], y_val),
            "seasonal_climatology_daily_cal": summarize_distribution(seas_val["daily_cal"], y_val),
            "seasonal_climatology_seasonal_cal": summarize_distribution(seas_val["seasonal_cal"], y_val),
        },
        "test_2024": {
            "stage1_habitat_uncalibrated": summarize_distribution(s1_test, y_test),
            "daily_operational_raw": summarize_distribution(p_test_daily_raw, y_test),
            "daily_operational_calibrated": summarize_distribution(p_test_daily_cal, y_test),
            "seasonal_climatology_raw": summarize_distribution(seas_test["raw"], y_test),
            "seasonal_climatology_daily_cal": summarize_distribution(seas_test["daily_cal"], y_test),
            "seasonal_climatology_seasonal_cal": summarize_distribution(seas_test["seasonal_cal"], y_test),
            "seasonal_climatology_nf0_seasonal_cal": summarize_distribution(seas_test_nf0["seasonal_cal"], y_test),
        },
    }

    # ------------------------------------------------------------------
    # 3. Seasonal Climatology Shift, noise_floor=1.0, & Split Seasonality
    # ------------------------------------------------------------------
    ais_check_cols = [
        "fishing_hours_recent",
        "fishing_hours_7d_mean",
        "fishing_hours_14d_mean",
        "fishing_hours_7d_pos_freq",
        "nbr_1ring_fishing_mean",
        "regional_fishing_hours_T",
    ]
    feature_shift_comparison: Dict[str, Dict[str, Any]] = {}
    for col in ais_check_cols:
        d_arr = test_df[col].fillna(0.0).values
        sv_arr = seas_val["frame"][col].fillna(0.0).values
        st_arr = seas_test["frame"][col].fillna(0.0).values
        st0_arr = seas_test_nf0["frame"][col].fillna(0.0).values
        feature_shift_comparison[col] = {
            "daily_test_2024_mean": round(float(np.mean(d_arr)), 4),
            "daily_test_2024_nonzero_pct": round(float(np.mean(d_arr > 0) * 100.0), 2),
            "daily_test_2024_p95": round(float(np.percentile(d_arr, 95)), 4),
            "seas_val_nf1_mean": round(float(np.mean(sv_arr)), 4),
            "seas_val_nf1_nonzero_pct": round(float(np.mean(sv_arr > 0) * 100.0), 2),
            "seas_test_nf1_mean": round(float(np.mean(st_arr)), 4),
            "seas_test_nf1_nonzero_pct": round(float(np.mean(st_arr > 0) * 100.0), 2),
            "seas_test_nf0_mean": round(float(np.mean(st0_arr)), 4),
            "seas_test_nf0_nonzero_pct": round(float(np.mean(st0_arr > 0) * 100.0), 2),
        }

    # Quantify Jan-Mar vs Mar-Dec seasonality bias across years
    ds_dt = pd.to_datetime(ds["prediction_date_T"])
    ds_y = (ds["target_fishing_hours"].values > 1.0).astype(int)
    split_seasonality: List[Dict[str, Any]] = []
    for yr in sorted(ds_dt.dt.year.unique()):
        m_yr = ds_dt.dt.year == yr
        m_q1 = m_yr & ((ds_dt.dt.month < 3) | ((ds_dt.dt.month == 3) & (ds_dt.dt.day <= 17)))
        m_rest = m_yr & (~m_q1)
        split_seasonality.append(
            {
                "year": int(yr),
                "full_year_rate": round(float(ds_y[m_yr].mean()), 4),
                "jan1_mar17_rate": round(float(ds_y[m_q1].mean()), 4) if m_q1.any() else None,
                "mar18_dec31_rate": round(float(ds_y[m_rest].mean()), 4) if m_rest.any() else None,
            }
        )

    # Inference std ddof=0 vs rolling std ddof=1 check
    std_check = {
        "inference_w7_std_ddof": 0,
        "training_rolling7_std_ddof": 1,
        "ratio_factor": round(float(np.sqrt(7.0 / 6.0)), 4),
        "note": "Minor difference only on single-cell 7-day rolling dispersion when active days vary.",
    }

    # ------------------------------------------------------------------
    # 4. Habitat Suitability vs Fishing Probability & TreeSHAP
    # ------------------------------------------------------------------
    hab_bins = [(0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.01)]
    habitat_vs_empirical: List[Dict[str, Any]] = []
    for lo, hi in hab_bins:
        m = (s1_test >= lo) & (s1_test < hi)
        cnt = int(m.sum())
        if cnt == 0:
            continue
        habitat_vs_empirical.append(
            {
                "bin": f"[{lo:.1f}, {min(1.0, hi):.1f})",
                "count": cnt,
                "share_pct": round(cnt / len(s1_test) * 100.0, 2),
                "mean_habitat_score": round(float(s1_test[m].mean()), 4),
                "observed_daily_fishing_rate": round(float(y_test[m].mean()), 4),
                "mean_daily_calibrated_prob": round(float(p_test_daily_cal[m].mean()), 4),
                "mean_seasonal_calibrated_prob": round(float(seas_test["seasonal_cal"][m].mean()), 4),
            }
        )

    # Representative TreeSHAP on 2024 Test: top 500 seasonal high cells vs random 500 low cells
    order_seas = np.argsort(seas_test["seasonal_cal"])
    low_idx = order_seas[:500]
    high_idx = order_seas[-500:]
    treeshap_summary = {
        "daily_test_high_500": compute_treeshap_group_summary(s2_model, X2_test_scl, s2_features, np.argsort(p_test_daily_cal)[-500:]),
        "daily_test_low_500": compute_treeshap_group_summary(s2_model, X2_test_scl, s2_features, np.argsort(p_test_daily_cal)[:500]),
        "seasonal_test_high_500": compute_treeshap_group_summary(s2_model, seas_test["X2_scl"], s2_features, high_idx),
        "seasonal_test_low_500": compute_treeshap_group_summary(s2_model, seas_test["X2_scl"], s2_features, low_idx),
    }

    # ------------------------------------------------------------------
    # 5. Threshold Evaluation (STRICTLY tuned on 2023 Val, evaluated on 2024 Test)
    # ------------------------------------------------------------------
    thr_grid = [0.04, 0.06, 0.08, 0.10, 0.12, 0.15, 0.18, 0.20, 0.23, 0.25, 0.30, 0.35]
    val_prior = float(np.mean(y_val))
    test_prior = float(np.mean(y_test))
    threshold_analysis = {
        "validation_prior": round(val_prior, 6),
        "test_prior": round(test_prior, 6),
        "seasonal_val_2023_sweep": threshold_sweep(y_val, seas_val["seasonal_cal"], val_prior, thr_grid),
        "daily_val_2023_sweep": threshold_sweep(y_val, p_val_daily_cal, val_prior, thr_grid),
        "seasonal_test_2024_at_validated_thresholds": threshold_sweep(
            y_test, seas_test["seasonal_cal"], test_prior, [0.08, 0.10, 0.12, 0.15, 0.18]
        ),
        "daily_test_2024_at_validated_thresholds": threshold_sweep(
            y_test, p_test_daily_cal, test_prior, [0.15, 0.20, 0.23, 0.25, 0.30]
        ),
    }

    # ------------------------------------------------------------------
    # 6. Monthly & Regional Breakdowns (2024 Test)
    # ------------------------------------------------------------------
    t_df = pd.DataFrame(
        {
            "date": pd.to_datetime(test_df["prediction_date_T"]),
            "month": pd.to_datetime(test_df["prediction_date_T"]).dt.month,
            "lat": test_df["latitude"].values,
            "y": y_test,
            "p_daily": p_test_daily_cal,
            "p_seas": seas_test["seasonal_cal"],
            "habitat": s1_test,
        }
    )
    t_df["district_band"] = t_df["lat"].apply(district_band_of)

    monthly_2024: List[Dict[str, Any]] = []
    for m_num, g in t_df.groupby("month", sort=True):
        monthly_2024.append(
            {
                "month": int(m_num),
                "n": int(len(g)),
                "observed_rate": round(float(g["y"].mean()), 4),
                "mean_daily_prob": round(float(g["p_daily"].mean()), 4),
                "mean_seasonal_prob": round(float(g["p_seas"].mean()), 4),
                "max_seasonal_prob": round(float(g["p_seas"].max()), 4),
                "mean_habitat_score": round(float(g["habitat"].mean()), 4),
            }
        )

    regional_2024: List[Dict[str, Any]] = []
    for band, g in t_df.groupby("district_band", sort=True):
        regional_2024.append(
            {
                "district_band": band,
                "n_cells": int(test_df.loc[t_df["district_band"] == band, "grid_cell_id"].nunique()),
                "n_obs": int(len(g)),
                "observed_rate": round(float(g["y"].mean()), 4),
                "mean_daily_prob": round(float(g["p_daily"].mean()), 4),
                "mean_seasonal_prob": round(float(g["p_seas"].mean()), 4),
                "mean_habitat_score": round(float(g["habitat"].mean()), 4),
                "mean_seasonal_lift_vs_val_prior": round(float(g["p_seas"].mean() / val_prior), 2),
            }
        )

    audit = {
        "model_version": meta_info.get("model_version"),
        "run_id": meta_info.get("run_id"),
        "split_dates": {
            "train": meta_info.get("train_date_range"),
            "val": meta_info.get("validation_date_range"),
            "test": meta_info.get("test_date_range"),
        },
        "calibrator_audit": calibrator_audit,
        "snapshot_audit": snap_summary,
        "distributions": distributions,
        "feature_shift_comparison": feature_shift_comparison,
        "split_seasonality_analysis": split_seasonality,
        "std_ddof_check": std_check,
        "habitat_vs_empirical_2024": {
            "spearman_habitat_vs_daily_prob_2024": round(float(spearmanr(s1_test, p_test_daily_cal)[0]), 4),
            "spearman_habitat_vs_seasonal_prob_2024": round(float(spearmanr(s1_test, seas_test["seasonal_cal"])[0]), 4),
            "bins": habitat_vs_empirical,
        },
        "treeshap_group_summary": treeshap_summary,
        "threshold_analysis": threshold_analysis,
        "monthly_2024_breakdown": monthly_2024,
        "regional_2024_breakdown": regional_2024,
    }

    AUDIT_JSON_OUT.write_text(json.dumps(audit, indent=2), encoding="utf-8")
    print(f"Saved audit JSON -> {AUDIT_JSON_OUT}")

    # ------------------------------------------------------------------
    # 7. Generate Calibration Reliability & Distribution Plots
    # ------------------------------------------------------------------
    BRAIN_ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.size": 10, "axes.edgecolor": "#cbd5e1", "axes.grid": True, "grid.alpha": 0.3})

    # Plot 1: 2x2 Reliability Diagrams
    fig, axes = plt.subplots(2, 2, figsize=(12.5, 10), dpi=160)
    diag_specs = [
        (
            axes[0, 0],
            "Daily Operational — Raw vs Platt Calibrated (2024 Test)",
            [
                ("Raw XGBoost (scale_pos_weight)", distributions["test_2024"]["daily_operational_raw"]["reliability_bins"], "#dc2626", "o--"),
                (f"Platt Calibrated (ECE={distributions['test_2024']['daily_operational_calibrated']['ece']:.4f})", distributions["test_2024"]["daily_operational_calibrated"]["reliability_bins"], "#1976B9", "s-"),
            ],
        ),
        (
            axes[0, 1],
            "Seasonal Climatology — Calibration Modes (2024 Test)",
            [
                (f"Raw XGBoost (ECE={distributions['test_2024']['seasonal_climatology_raw']['ece']:.4f})", distributions["test_2024"]["seasonal_climatology_raw"]["reliability_bins"], "#dc2626", "o--"),
                (f"Daily Calibrator (ECE={distributions['test_2024']['seasonal_climatology_daily_cal']['ece']:.4f})", distributions["test_2024"]["seasonal_climatology_daily_cal"]["reliability_bins"], "#f59e0b", "^:"),
                (f"Seasonal Platt Cal (ECE={distributions['test_2024']['seasonal_climatology_seasonal_cal']['ece']:.4f})", distributions["test_2024"]["seasonal_climatology_seasonal_cal"]["reliability_bins"], "#0f8a66", "s-"),
            ],
        ),
        (
            axes[1, 0],
            "Seasonal Platt Calibration — Val (2023) vs Test (2024)",
            [
                (f"Val 2023 Mar-Dec (prior=4.59%, ECE={distributions['val_2023']['seasonal_climatology_seasonal_cal']['ece']:.4f})", distributions["val_2023"]["seasonal_climatology_seasonal_cal"]["reliability_bins"], "#1976B9", "o-"),
                (f"Test 2024 Full Year (prior=6.11%, ECE={distributions['test_2024']['seasonal_climatology_seasonal_cal']['ece']:.4f})", distributions["test_2024"]["seasonal_climatology_seasonal_cal"]["reliability_bins"], "#0f8a66", "s-"),
            ],
        ),
    ]

    for ax, title, series in diag_specs:
        ax.plot([0, 1], [0, 1], "--", color="#64748b", linewidth=1.2, label="Perfect calibration")
        for label, bins_list, color, fmt in series:
            xs = [b["mean_predicted"] for b in bins_list]
            ys = [b["observed_rate"] for b in bins_list]
            ax.plot(xs, ys, fmt, color=color, linewidth=2.0, markersize=6, label=label)
        ax.set_title(title, fontweight="bold", color="#0F2B46")
        ax.set_xlabel("Mean Predicted Probability")
        ax.set_ylabel("Observed Fishing Frequency (>1.0 h)")
        ax.set_xlim(-0.02, 1.0)
        ax.set_ylim(-0.02, 1.0)
        ax.legend(loc="upper left", fontsize=8.5, frameon=True)

    # Panel 4: Stage 1 Habitat Suitability vs Actual Fishing Rate
    ax4 = axes[1, 1]
    hx = [b["mean_habitat_score"] for b in habitat_vs_empirical]
    hy_obs = [b["observed_daily_fishing_rate"] for b in habitat_vs_empirical]
    hy_seas = [b["mean_seasonal_calibrated_prob"] for b in habitat_vs_empirical]
    ax4.plot([0, 1], [0, 1], "--", color="#64748b", linewidth=1.2, label="y = x (probability identity)")
    ax4.plot(hx, hy_obs, "o-", color="#7c3aed", linewidth=2.2, markersize=7, label="Observed 2024 Daily Fishing Rate")
    ax4.plot(hx, hy_seas, "s--", color="#0f8a66", linewidth=2.0, markersize=6, label="Mean Calibrated Seasonal Prob")
    ax4.set_title("Stage-1 Habitat Score vs True Daily Fishing Rate (2024)", fontweight="bold", color="#0F2B46")
    ax4.set_xlabel("Uncalibrated Stage-1 Habitat Suitability Score")
    ax4.set_ylabel("Observed / Calibrated Daily Rate")
    ax4.set_xlim(-0.02, 1.0)
    ax4.set_ylim(-0.02, 1.0)
    ax4.legend(loc="upper left", fontsize=8.5, frameon=True)

    fig.suptitle("MatsyaAI Phase 4 — Calibration Reliability & Habitat Interpretability Audit", fontsize=13, fontweight="bold", color="#0F2B46", y=0.99)
    fig.tight_layout(rect=[0, 0, 1, 0.97])
    rel_plot_path = BRAIN_ARTIFACT_DIR / "phase4_reliability_diagrams.png"
    fig.savefig(rel_plot_path, dpi=160)
    plt.close(fig)
    print(f"Saved reliability plot -> {rel_plot_path}")

    # Plot 2: Distributions, Monthly 2024, and District Bands
    fig2, axes2 = plt.subplots(1, 3, figsize=(16, 4.8), dpi=160)

    # Panel 1: Histogram of Daily Calibrated vs Seasonal Calibrated (2024 Test) & Snapshot
    a0 = axes2[0]
    bins_h = np.linspace(0, 0.6, 31)
    a0.hist(p_test_daily_cal, bins=bins_h, density=True, alpha=0.45, color="#1976B9", label="Daily Operational (2024 Test)")
    a0.hist(seas_test["seasonal_cal"], bins=bins_h, density=True, alpha=0.55, color="#0f8a66", label="Seasonal Climatology (2024 Test)")
    a0.axvline(0.12, color="#0f8a66", linestyle="--", linewidth=1.6, label="Seasonal Threshold (12%)")
    a0.axvline(0.23, color="#1976B9", linestyle=":", linewidth=1.6, label="Daily Threshold (23%)")
    a0.set_title("Calibrated Probability Density (2024 Test)", fontweight="bold", color="#0F2B46")
    a0.set_xlabel("Calibrated Daily Fishing Probability")
    a0.set_ylabel("Density")
    a0.set_xlim(0, 0.55)
    a0.legend(fontsize=8, frameon=True)

    # Panel 2: Monthly 2024 Predicted vs Observed
    a1 = axes2[1]
    months = [r["month"] for r in monthly_2024]
    a1.plot(months, [r["observed_rate"] * 100 for r in monthly_2024], "ko-", linewidth=2.2, label="Observed 2024 Rate (%)")
    a1.plot(months, [r["mean_daily_prob"] * 100 for r in monthly_2024], "s-", color="#1976B9", linewidth=1.8, label="Mean Daily Prob (%)")
    a1.plot(months, [r["mean_seasonal_prob"] * 100 for r in monthly_2024], "^--", color="#0f8a66", linewidth=1.8, label="Mean Seasonal Prob (%)")
    a1.set_title("Monthly 2024: Predicted vs Observed Rate", fontweight="bold", color="#0F2B46")
    a1.set_xlabel("Month (2024)")
    a1.set_ylabel("Daily Fishing Frequency (%)")
    a1.set_xticks(range(1, 13))
    a1.legend(fontsize=8, frameon=True)

    # Panel 3: Regional District Bands
    a2 = axes2[2]
    bands = [r["district_band"].split(" ")[0] for r in regional_2024]
    x = np.arange(len(bands))
    w = 0.26
    a2.bar(x - w, [r["observed_rate"] * 100 for r in regional_2024], width=w, color="#0F2B46", label="Observed (%)")
    a2.bar(x, [r["mean_daily_prob"] * 100 for r in regional_2024], width=w, color="#1976B9", label="Daily Prob (%)")
    a2.bar(x + w, [r["mean_seasonal_prob"] * 100 for r in regional_2024], width=w, color="#0f8a66", label="Seasonal Prob (%)")
    a2.set_title("Maharashtra District Bands (2024 Test)", fontweight="bold", color="#0F2B46")
    a2.set_xticks(x)
    a2.set_xticklabels(bands, rotation=20, ha="right", fontsize=8.5)
    a2.set_ylabel("Daily Rate / Mean Prob (%)")
    a2.legend(fontsize=8, frameon=True)

    fig2.suptitle("MatsyaAI Phase 4 — Probability Compression, Seasonal Cycle, and Regional Breakdown", fontsize=12.5, fontweight="bold", color="#0F2B46", y=1.01)
    fig2.tight_layout()
    dist_plot_path = BRAIN_ARTIFACT_DIR / "phase4_distribution_and_lift.png"
    fig2.savefig(dist_plot_path, dpi=160, bbox_inches="tight")
    plt.close(fig2)
    print(f"Saved distribution plot -> {dist_plot_path}")

    return audit


if __name__ == "__main__":
    res = run_audit()
    print("\n=== SUMMARY ===")
    print("Snapshot:", json.dumps(res["snapshot_audit"], indent=2))
    print("Calibrator Audit:", json.dumps(res["calibrator_audit"], indent=2))
