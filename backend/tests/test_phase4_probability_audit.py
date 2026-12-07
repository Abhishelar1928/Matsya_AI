"""
MatsyaAI Maharashtra — Regression Tests for Phase 4 Calibration, Relative Lift & Thresholds.

Tests:
1. Single-application Platt calibration (monotonic, bounded in [0, 1], not double-calibrated).
2. Phase4InferencePipeline returns historical_baseline_probability and exact relative_activity_lift.
3. Seasonal vs daily operational threshold separation (0.12 vs 0.23) and binary flag consistency.
4. Stage-1 habitat_suitability_score remains strictly uncalibrated & distinct from Stage-2 calibrated probabilities.
"""

from __future__ import annotations

import json
import numpy as np
import pytest

from backend.app.ml.config import PHASE4_METADATA_PATH, PHASE4_THRESHOLD_PATH
from backend.app.ml.inference import Phase4InferencePipeline


@pytest.fixture
def phase4_pipeline():
    pipe = Phase4InferencePipeline(demo_mode=True, prefer_phase4=True)
    pipe.load_artifacts()
    return pipe


def test_platt_calibrators_monotonic_and_single_application(phase4_pipeline):
    """Verify both daily and seasonal Platt calibrators are monotonic and applied exactly once."""
    grid_raw = np.linspace(0.01, 0.99, 50)
    daily_cal = phase4_pipeline._calibrator.predict_proba(grid_raw)
    seas_cal = phase4_pipeline._seasonal_calibrator.predict_proba(grid_raw)

    assert np.all((daily_cal >= 0.0) & (daily_cal <= 1.0))
    assert np.all((seas_cal >= 0.0) & (seas_cal <= 1.0))
    assert np.all(np.diff(daily_cal) >= 0.0)
    assert np.all(np.diff(seas_cal) >= 0.0)

    # Confirm predict() matches single-pass calibration and strictly differs from double-pass
    preds = phase4_pipeline.predict()
    grid_cells = phase4_pipeline._generate_grid()
    env_df, _ = phase4_pipeline._fetch_current_env(grid_cells)
    from datetime import datetime, timezone
    feat_df = phase4_pipeline._build_phase4_features(
        grid_cells, env_df, datetime.fromisoformat(preds[0]["prediction_timestamp"]).astimezone(timezone.utc)
    )
    X1 = phase4_pipeline._stage1_scaler.transform(
        phase4_pipeline._stage1_imputer.transform(feat_df[phase4_pipeline._stage1_features])
    )
    feat_df["habitat_suitability_score"] = np.clip(phase4_pipeline._stage1_model.predict_proba(X1)[:, 1], 0.0, 1.0)
    X2 = phase4_pipeline._stage2_scaler.transform(
        phase4_pipeline._stage2_imputer.transform(feat_df[phase4_pipeline._stage2_features])
    )
    raw_probs = np.clip(phase4_pipeline._stage2_model.predict_proba(X2)[:, 1], 0.0, 1.0)

    cal_obj = (
        phase4_pipeline._seasonal_calibrator
        if preds[0]["prediction_mode"] == "seasonal_climatology"
        else phase4_pipeline._calibrator
    )
    single_pass = np.round(np.clip(cal_obj.predict_proba(raw_probs), 0.0, 1.0), 4)
    double_pass = np.round(np.clip(cal_obj.predict_proba(single_pass), 0.0, 1.0), 4)
    actual_probs = np.array([p["predicted_apparent_fishing_probability"] for p in preds], dtype=float)

    assert np.max(np.abs(actual_probs - single_pass)) <= 1e-4
    assert np.max(np.abs(actual_probs - double_pass)) > 1e-2


def test_historical_baseline_and_relative_lift_consistency(phase4_pipeline):
    """Verify baseline probability and relative_activity_lift are emitted and numerically exact."""
    preds = phase4_pipeline.predict()
    prov = phase4_pipeline.get_last_provenance()
    meta = json.loads(PHASE4_METADATA_PATH.read_text())
    expected_baseline = round(float(meta["validation_metrics"]["prevalence"]), 4)

    assert prov["historical_baseline_probability"] == pytest.approx(expected_baseline, abs=1e-4)
    for rec in preds:
        prob = rec["predicted_apparent_fishing_probability"]
        base = rec["historical_baseline_probability"]
        lift = rec["relative_activity_lift"]
        assert base == pytest.approx(expected_baseline, abs=1e-4)
        assert 0.0 < base < 0.25
        assert lift == pytest.approx(round(prob / base, 2), abs=1e-9)


def test_seasonal_vs_daily_threshold_separation(phase4_pipeline):
    """Verify seasonal_climatology uses 0.12 and daily_operational uses 0.23 cleanly."""
    thresh_cfg = json.loads(PHASE4_THRESHOLD_PATH.read_text())
    assert thresh_cfg["decision_threshold"] == pytest.approx(0.23, abs=1e-4)
    assert thresh_cfg["seasonal_decision_threshold"] == pytest.approx(0.12, abs=1e-4)

    preds = phase4_pipeline.predict()
    thr = preds[0]["decision_threshold"]
    if preds[0]["prediction_mode"] == "seasonal_climatology":
        assert thr == pytest.approx(thresh_cfg["seasonal_decision_threshold"], abs=1e-4)
    else:
        assert thr == pytest.approx(thresh_cfg["decision_threshold"], abs=1e-4)

    for rec in preds:
        expected_bin = 1 if rec["predicted_apparent_fishing_probability"] >= thr else 0
        assert rec["predicted_apparent_fishing_binary"] == expected_bin


def test_habitat_score_distinct_from_calibrated_probability(phase4_pipeline):
    """Verify uncalibrated Stage-1 habitat scores stay higher/distinct from calibrated Stage-2 probabilities."""
    preds = phase4_pipeline.predict()
    hab_scores = np.array([p["habitat_suitability_score"] for p in preds], dtype=float)
    probs = np.array([p["predicted_apparent_fishing_probability"] for p in preds], dtype=float)

    assert np.all((hab_scores >= 0.0) & (hab_scores <= 1.0))
    assert np.mean(hab_scores) > np.mean(probs)
    assert np.max(hab_scores) > 0.5
