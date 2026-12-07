"""
MatsyaAI Community Intelligence Network — Isolated Experimental Trainer & Promotion Gate.

Guarantees:
1. Frozen Phase 4 artifacts (`backend/app/ml/artifacts/phase4_*`) remain the untouched
   production baseline fallback (`fallback_model_version = "Phase4_SpatioOcean_v1"`).
2. Evaluates CPUE regression & binary productive-trip calibration across THREE strict
   leakage-free axes:
     - Contributor-disjoint CV (grouped strictly on `contributor_id`)
     - Geographic district-band holdout (`district_band`)
     - Strict chronological temporal holdout (earliest 75% dates train -> final 25% test)
3. Enforces statistically defensible promotion floors (`300` verified trips, `20` unique
   contributors, `20` sufficiently sampled cells, `6` distinct months, paired bootstrap
   95% CI improvement over baseline, ECE <= 0.05, improvement across >= 3 coastal regions,
   and zero blocking reporting bias alerts).
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    brier_score_loss,
    mean_absolute_error,
    precision_score,
    recall_score,
    root_mean_squared_error,
)
from sklearn.model_selection import GroupKFold
from sklearn.preprocessing import OneHotEncoder
from xgboost import XGBClassifier, XGBRegressor

from ml.models.phase4_pipeline import compute_reliability_diagram

MIN_VERIFIED_FOR_EXPERIMENTAL = 20
MIN_CONTRIBUTORS_FOR_EXPERIMENTAL = 3

MIN_VERIFIED_FOR_PROMOTION = 300
MIN_CONTRIBUTORS_FOR_PROMOTION = 20
MIN_SUFFICIENT_CELLS_FOR_PROMOTION = 20
MIN_DISTINCT_MONTHS_FOR_PROMOTION = 6
MIN_REGIONS_IMPROVED = 3
MAX_CALIBRATION_ECE = 0.05

BASELINE_PRODUCTION_MODEL_VERSION = "Phase4_SpatioOcean_v1"
EXPERIMENTAL_MODEL_VERSION = "Community_Experimental_XGB_v2"


def paired_bootstrap_mae_ci(
    y_true: np.ndarray,
    pred_exp: np.ndarray,
    pred_base: np.ndarray,
    n_boot: int = 400,
    seed: int = 42,
) -> Tuple[float, float, float]:
    """
    Compute mean MAE delta (`exp - base`, negative is better) and 95% paired bootstrap CI.
    """
    err_diff = np.abs(y_true - pred_exp) - np.abs(y_true - pred_base)
    n = len(err_diff)
    if n == 0:
        return 0.0, 0.0, 0.0
    rng = np.random.default_rng(seed)
    boot_means = np.empty(n_boot, dtype=float)
    for b in range(n_boot):
        idx = rng.integers(0, n, size=n)
        boot_means[b] = float(np.mean(err_diff[idx]))
    lo, hi = np.percentile(boot_means, [2.5, 97.5])
    return round(float(np.mean(err_diff)), 4), round(float(lo), 4), round(float(hi), 4)


def check_model_promotion_gate(
    baseline_eval: Optional[Dict[str, Any]],
    experimental_eval: Optional[Dict[str, Any]],
    bias_stats: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Verify statistical sufficiency, multi-axis generalization, calibration, and absence
    of reporting bias before allowing promotion to COMMUNITY_ENHANCED_MODE.
    """
    reasons: List[str] = []
    n_ver = int(bias_stats.get("total_verified", 0))
    n_contrib = int(bias_stats.get("unique_contributors_verified", 0))
    n_suff_cells = int(bias_stats.get("spatial_coverage_sufficient_cells", 0))
    n_months = len(bias_stats.get("monthly_distribution") or {})
    alerts = set(bias_stats.get("bias_alerts") or [])

    if n_ver < MIN_VERIFIED_FOR_PROMOTION:
        reasons.append(f"Need >= {MIN_VERIFIED_FOR_PROMOTION} verified trips (have {n_ver}).")
    if n_contrib < MIN_CONTRIBUTORS_FOR_PROMOTION:
        reasons.append(f"Need >= {MIN_CONTRIBUTORS_FOR_PROMOTION} unique verified contributors (have {n_contrib}).")
    if n_suff_cells < MIN_SUFFICIENT_CELLS_FOR_PROMOTION:
        reasons.append(f"Need >= {MIN_SUFFICIENT_CELLS_FOR_PROMOTION} cells with >=3 reports (have {n_suff_cells}).")
    if n_months < MIN_DISTINCT_MONTHS_FOR_PROMOTION:
        reasons.append(f"Need >= {MIN_DISTINCT_MONTHS_FOR_PROMOTION} distinct observation months (have {n_months}).")

    blocking_alerts = alerts.intersection({
        "high_single_contributor_concentration",
        "spatial_regional_concentration",
        "possible_success_only_reporting_bias",
        "excessive_zero_catch_dominance",
        "temporal_single_month_concentration",
        "single_gear_or_boat_dominance",
    })
    if blocking_alerts:
        reasons.append(f"Blocking sampling bias alerts present: {sorted(blocking_alerts)}.")

    if not baseline_eval or not experimental_eval:
        reasons.append("Multi-axis holdout comparison metrics against baseline are required.")
    else:
        base_mae = float(baseline_eval.get("cpue_mae", float("inf")))
        exp_mae = float(experimental_eval.get("cpue_mae", float("inf")))
        ci_hi = float(experimental_eval.get("mae_delta_ci95_upper", 1.0))
        if exp_mae >= base_mae or ci_hi >= 0.0:
            reasons.append(
                f"CPUE MAE ({exp_mae:.3f} vs baseline {base_mae:.3f}, CI95 upper={ci_hi:.3f}) lacks statistically significant improvement."
            )
        regions_improved = int(experimental_eval.get("regions_improved", 0))
        if regions_improved < MIN_REGIONS_IMPROVED:
            reasons.append(
                f"Improvement must hold across >= {MIN_REGIONS_IMPROVED} coastal regions (improved: {regions_improved})."
            )
        ece = experimental_eval.get("binary_ece")
        if ece is not None and float(ece) > MAX_CALIBRATION_ECE:
            reasons.append(f"Productive-trip calibration ECE ({float(ece):.4f}) exceeds {MAX_CALIBRATION_ECE}.")
        temporal_mae = experimental_eval.get("temporal_holdout_cpue_mae")
        temporal_base = baseline_eval.get("temporal_holdout_cpue_mae")
        if temporal_mae is not None and temporal_base is not None and float(temporal_mae) >= float(temporal_base):
            reasons.append(
                f"Temporal holdout MAE ({float(temporal_mae):.3f}) did not beat baseline ({float(temporal_base):.3f})."
            )

    approved = len(reasons) == 0
    if approved:
        operating_mode = "COMMUNITY_ENHANCED_MODE"
    elif n_ver >= MIN_VERIFIED_FOR_EXPERIMENTAL and n_contrib >= MIN_CONTRIBUTORS_FOR_EXPERIMENTAL and experimental_eval is not None:
        operating_mode = "EXPERIMENTAL_MODE"
    else:
        operating_mode = "BASELINE_MODE"

    return {
        "approved": approved,
        "operating_mode": operating_mode,
        "fallback_to_baseline": not approved,
        "fallback_model_version": BASELINE_PRODUCTION_MODEL_VERSION,
        "experimental_model_version": EXPERIMENTAL_MODEL_VERSION,
        "blocking_reasons": reasons,
    }


def _fit_predict_cpue_and_binary(
    tr: pd.DataFrame,
    te: pd.DataFrame,
    num_cols: List[str],
    cat_cols: List[str],
    random_state: int = 42,
):
    y_tr = tr["target_cpue_kg_per_hour"].values.astype(float)
    y_bin_tr = (tr["is_zero_catch"].values == 0).astype(int)

    imp = SimpleImputer(strategy="median", keep_empty_features=True)
    enc = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
    X_tr = np.hstack([imp.fit_transform(tr[num_cols]), enc.fit_transform(tr[cat_cols])])
    X_te = np.hstack([imp.transform(te[num_cols]), enc.transform(te[cat_cols])])

    reg = XGBRegressor(
        n_estimators=80,
        max_depth=3,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.8,
        reg_lambda=3.0,
        random_state=random_state,
    )
    reg.fit(X_tr, y_tr)
    pred_cpue = np.maximum(0.0, reg.predict(X_te))
    base_cpue = np.full(len(te), float(np.median(y_tr)), dtype=float)

    if len(np.unique(y_bin_tr)) >= 2:
        clf = XGBClassifier(
            n_estimators=80,
            max_depth=3,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            reg_lambda=3.0,
            eval_metric="logloss",
            random_state=random_state,
        )
        clf.fit(X_tr, y_bin_tr)
        pred_bin_prob = np.clip(clf.predict_proba(X_te)[:, 1], 0.0, 1.0)
    else:
        pred_bin_prob = np.full(len(te), float(np.mean(y_bin_tr)), dtype=float)

    return pred_cpue, base_cpue, pred_bin_prob


def run_experimental_cpue_evaluation(
    dataset_df: pd.DataFrame,
    bias_stats: Dict[str, Any],
    dataset_version: Optional[str] = None,
    dataset_sha256: Optional[str] = None,
    random_state: int = 42,
) -> Dict[str, Any]:
    """
    Run isolated three-axis evaluation (contributor-disjoint CV, geographic holdout,
    strict chronological holdout) without modifying any production Phase 4 artifacts.
    """
    n = len(dataset_df)
    n_contrib = int(bias_stats.get("unique_contributors_verified", 0))
    if n < MIN_VERIFIED_FOR_EXPERIMENTAL or n_contrib < MIN_CONTRIBUTORS_FOR_EXPERIMENTAL:
        gate = check_model_promotion_gate(None, None, bias_stats)
        return {
            "status": "INSUFFICIENT_DATA",
            "operating_mode": gate["operating_mode"],
            "promotion_gate": gate,
            "model_version": EXPERIMENTAL_MODEL_VERSION,
            "fallback_model_version": BASELINE_PRODUCTION_MODEL_VERSION,
            "dataset_version": dataset_version,
            "dataset_sha256": dataset_sha256,
            "metrics": None,
        }

    num_cols = [
        "cell_latitude",
        "cell_longitude",
        "day_of_year",
        "month",
        "target_community_effort_hours",
        "depth_m",
        "seabed_slope",
        "sst",
        "chl_a",
    ]
    cat_cols = ["boat_category", "fishing_method"]
    work = dataset_df.reset_index(drop=True).copy()
    y = work["target_cpue_kg_per_hour"].values.astype(float)
    y_bin = (work["is_zero_catch"].values == 0).astype(int)

    # Axis 1: Strictly contributor-disjoint CV (contributor NEVER split across train & eval)
    contrib_groups = work["contributor_id"].astype(str).values
    n_splits = min(5, len(np.unique(contrib_groups)))
    if n_splits < 2:
        gate = check_model_promotion_gate(None, None, bias_stats)
        return {
            "status": "INSUFFICIENT_CONTRIBUTOR_GROUPS",
            "operating_mode": gate["operating_mode"],
            "promotion_gate": gate,
            "metrics": None,
        }

    gkf = GroupKFold(n_splits=n_splits)
    oof_cpue = np.zeros(n, dtype=float)
    oof_base = np.zeros(n, dtype=float)
    oof_prob = np.zeros(n, dtype=float)

    for tr_idx, te_idx in gkf.split(work, y, groups=contrib_groups):
        p_c, b_c, p_b = _fit_predict_cpue_and_binary(
            work.iloc[tr_idx], work.iloc[te_idx], num_cols, cat_cols, random_state=random_state
        )
        oof_cpue[te_idx] = p_c
        oof_base[te_idx] = b_c
        oof_prob[te_idx] = p_b

    exp_mae = float(mean_absolute_error(y, oof_cpue))
    exp_rmse = float(root_mean_squared_error(y, oof_cpue))
    base_mae = float(mean_absolute_error(y, oof_base))
    base_rmse = float(root_mean_squared_error(y, oof_base))
    delta_mean, ci_lo, ci_hi = paired_bootstrap_mae_ci(y, oof_cpue, oof_base, seed=random_state)

    brier = float(brier_score_loss(y_bin, oof_prob))
    rel = compute_reliability_diagram(y_bin, oof_prob)
    pred_cls = (oof_prob >= 0.5).astype(int)
    prec = float(precision_score(y_bin, pred_cls, zero_division=0))
    rec = float(recall_score(y_bin, pred_cls, zero_division=0))

    # Axis 2: Geographic district-band leave-one-band-out holdout
    geo_eval: Dict[str, Dict[str, Any]] = {}
    regions_improved = 0
    for band, g in work.groupby("district_band"):
        te_mask = work["district_band"] == band
        tr_sub = work[~te_mask]
        te_sub = work[te_mask]
        if len(tr_sub) < 5 or len(te_sub) == 0:
            continue
        p_geo, b_geo, _ = _fit_predict_cpue_and_binary(tr_sub, te_sub, num_cols, cat_cols, random_state=random_state)
        r_exp = float(mean_absolute_error(y[te_mask.values], p_geo))
        r_base = float(mean_absolute_error(y[te_mask.values], b_geo))
        if r_exp < r_base:
            regions_improved += 1
        geo_eval[str(band)] = {
            "n": int(len(te_sub)),
            "baseline_mae": round(r_base, 3),
            "experimental_mae": round(r_exp, 3),
        }

    # Axis 3: Strict chronological temporal holdout (earliest 75% dates -> latest 25% dates)
    unique_dates = sorted(work["trip_date"].astype(str).unique())
    temporal_exp_mae: Optional[float] = None
    temporal_base_mae: Optional[float] = None
    if len(unique_dates) >= 4:
        cut_idx = max(2, int(len(unique_dates) * 0.75))
        tr_dates = set(unique_dates[:cut_idx])
        te_dates = set(unique_dates[cut_idx:])
        tr_t = work[work["trip_date"].astype(str).isin(tr_dates)]
        te_t = work[work["trip_date"].astype(str).isin(te_dates)]
        if len(tr_t) >= 5 and len(te_t) >= 2:
            p_t, b_t, _ = _fit_predict_cpue_and_binary(tr_t, te_t, num_cols, cat_cols, random_state=random_state)
            temporal_exp_mae = round(float(mean_absolute_error(te_t["target_cpue_kg_per_hour"].values, p_t)), 4)
            temporal_base_mae = round(float(mean_absolute_error(te_t["target_cpue_kg_per_hour"].values, b_t)), 4)

    baseline_eval = {
        "cpue_mae": round(base_mae, 4),
        "cpue_rmse": round(base_rmse, 4),
        "temporal_holdout_cpue_mae": temporal_base_mae,
    }
    experimental_eval = {
        "cpue_mae": round(exp_mae, 4),
        "cpue_rmse": round(exp_rmse, 4),
        "mae_delta_vs_baseline": delta_mean,
        "mae_delta_ci95_lower": ci_lo,
        "mae_delta_ci95_upper": ci_hi,
        "binary_brier": round(brier, 4),
        "binary_ece": round(float(rel["ece"]), 4),
        "binary_precision": round(prec, 4),
        "binary_recall": round(rec, 4),
        "regions_improved": regions_improved,
        "geographic_holdout": geo_eval,
        "temporal_holdout_cpue_mae": temporal_exp_mae,
    }
    gate = check_model_promotion_gate(baseline_eval, experimental_eval, bias_stats)
    return {
        "status": "EVALUATED",
        "operating_mode": gate["operating_mode"],
        "model_version": EXPERIMENTAL_MODEL_VERSION,
        "fallback_model_version": BASELINE_PRODUCTION_MODEL_VERSION,
        "dataset_version": dataset_version,
        "dataset_sha256": dataset_sha256,
        "baseline_eval": baseline_eval,
        "experimental_eval": experimental_eval,
        "promotion_gate": gate,
    }
