"""
MatsyaAI Maharashtra — Community Intelligence Network Security, Privacy,
Synthetic Data Integrity & ML Reliability Test Suite.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import numpy as np
import pytest

from backend.app.core.security import (
    SlidingWindowRateLimiter,
    create_access_token,
    hash_password,
    safe_resolve_media_path,
    strip_jpeg_exif,
    verify_access_token,
    verify_password,
)
from backend.app.services.community.validation import (
    aggregate_community_map_cells,
    compute_bias_and_coverage_metrics,
    compute_data_quality_score,
    compute_trip_points,
    cross_validate_trip,
    snap_to_grid_cell,
    validate_trip_submission,
)
from ml.community.dataset_pipeline import build_community_ml_dataset
from ml.community.experimental_trainer import (
    check_model_promotion_gate,
    run_experimental_cpue_evaluation,
)


def _sample_trip(
    contributor_id: str = "u1",
    trip_date: str = "2026-11-20",
    lat: float = 16.92,
    lon: float = 73.12,
    is_zero: bool = False,
    qty: float = 40.0,
    duration: float = 4.0,
    status: str = "verified",
    boat: str = "motorized_small",
    method: str = "gillnet",
    reported_at: str = "2026-11-20T10:00:00+00:00",
):
    return {
        "id": f"trip_{contributor_id}_{trip_date}_{lat}_{lon}_{qty}_{method}",
        "client_submission_id": f"sub_{contributor_id}_{trip_date}_{lat}_{lon}_{qty}_{method}",
        "contributor_id": contributor_id,
        "trip_date": trip_date,
        "departure_location": "Ratnagiri - Mirkarwada",
        "fishing_latitude": lat,
        "fishing_longitude": lon,
        "grid_cell_id": snap_to_grid_cell(lat, lon)[0],
        "gps_source": "gps",
        "fishing_duration_hours": duration,
        "fishing_method": method,
        "boat_category": boat,
        "is_zero_catch": is_zero,
        "total_catch_kg": 0.0 if is_zero else qty,
        "cpue_kg_per_hour": 0.0 if is_zero else round(qty / duration, 4),
        "catches": [] if is_zero else [
            {
                "species_id": "pomfret_silver",
                "species_english": "Silver Pomfret",
                "species_marathi": "पापलेट (सफेद)",
                "quantity_kg": qty,
            }
        ],
        "verification_status": status,
        "quality_score": 0.85,
        "reported_at": reported_at,
        "is_deleted": False,
        "contributor": {"id": contributor_id, "consent_ml_training": True},
    }


def test_security_hashing_tokens_exif_path_traversal_and_rate_limit(tmp_path):
    pw_hash = hash_password("SecretBoat99")
    assert verify_password("SecretBoat99", pw_hash) is True
    assert verify_password("WrongPass", pw_hash) is False

    token = create_access_token("u1", "ramesh", "fisherman", token_version=2, ttl_hours=1, secret="unit-secret")
    claims = verify_access_token(token, secret="unit-secret")
    assert claims["sub"] == "u1"
    assert claims["ver"] == 2

    with pytest.raises(ValueError):
        verify_access_token(token + "tamper", secret="unit-secret")

    expired = create_access_token("u1", "ramesh", "fisherman", ttl_hours=-1, secret="unit-secret")
    with pytest.raises(ValueError, match="expired"):
        verify_access_token(expired, secret="unit-secret")

    # Path traversal protection
    media_root = tmp_path / "media"
    media_root.mkdir()
    ok_path = safe_resolve_media_path(str(media_root / "img.jpg"), media_root)
    assert ok_path.parent == media_root.resolve()
    with pytest.raises(ValueError, match="escapes"):
        safe_resolve_media_path(str(media_root / ".." / "secret.txt"), media_root)

    # EXIF GPS stripping from JPEG
    raw_jpg = b"\xff\xd8\xff\xe1\x00\x12Exif\x00\x00GPS_LAT_16.92\xff\xda\x00\x02\x00\xff\xd9"
    stripped = strip_jpeg_exif(raw_jpg)
    assert b"GPS_LAT_16.92" not in stripped
    assert stripped.startswith(b"\xff\xd8") and stripped.endswith(b"\xff\xd9")

    limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=60)
    assert limiter.allow("ip1") is True
    assert limiter.allow("ip1") is True
    assert limiter.allow("ip1") is False


def test_synthetic_community_data_integrity_scenarios():
    now = datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc)

    # 1. Zero community submissions -> safe BASELINE_MODE
    s_empty = compute_bias_and_coverage_metrics([])
    assert s_empty["operating_mode"] == "BASELINE_MODE"
    assert s_empty["baseline_model_active"] is True
    assert "no_verified_community_data" in s_empty["bias_alerts"]

    # 2. One contributor submitting 200 reports -> contributor concentration detected
    single_user = [_sample_trip("spam_u1", f"2026-{(i % 9) + 1:02d}-{(i % 27) + 1:02d}", is_zero=(i % 5 == 0)) for i in range(200)]
    s_single = compute_bias_and_coverage_metrics(single_user)
    assert s_single["contributor_concentration"]["top1_share"] == 1.0
    assert "low_unique_contributor_count" in s_single["bias_alerts"]

    # 3. Single coastal region + successful-catch-only reporting + single month
    mono_region = [
        _sample_trip(f"u{i}", f"2026-11-{(i % 20) + 1:02d}", lat=16.90, lon=73.10, is_zero=False)
        for i in range(15)
    ]
    s_mono = compute_bias_and_coverage_metrics(mono_region)
    assert "possible_success_only_reporting_bias" in s_mono["bias_alerts"]
    assert "temporal_single_month_concentration" in s_mono["bias_alerts"]
    assert "single_gear_or_boat_dominance" in s_mono["bias_alerts"]

    # 4. Large numbers of zero-catch observations (>85%)
    mostly_zero = [_sample_trip(f"uz{i}", "2026-11-10", is_zero=True) for i in range(18)] + [
        _sample_trip("uz99", "2026-11-11", is_zero=False)
    ]
    s_zero = compute_bias_and_coverage_metrics(mostly_zero)
    assert "excessive_zero_catch_dominance" in s_zero["bias_alerts"]

    # 5. Incorrect GPS / Conflicting timestamps / Boat capacity / Implausible catch / Duplicate
    bad_gps = validate_trip_submission(
        {
            "client_submission_id": "bad-gps-001",
            "trip_date": "2026-12-01",
            "departure_location": "Malvan",
            "fishing_latitude": 200.0,
            "fishing_longitude": 73.1,
            "fishing_duration_hours": -1.0,
            "fishing_method": "gillnet",
            "boat_category": "motorized_small",
            "is_zero_catch": True,
            "catches": [],
        },
        now=now,
    )
    assert bad_gps["valid"] is False

    conflict_and_cap = validate_trip_submission(
        {
            "client_submission_id": "conf-001",
            "trip_date": "2026-11-15",
            "departure_time": "2026-11-20T06:00:00+00:00",
            "return_time": "2026-11-20T10:00:00+00:00",
            "departure_location": "Alibag",
            "fishing_latitude": 18.60,
            "fishing_longitude": 72.70,
            "fishing_duration_hours": 4.0,
            "fishing_method": "gillnet",
            "boat_category": "non_motorized",
            "is_zero_catch": False,
            "catches": [{"species_id": "mackerel", "quantity_kg": 450.0}],
        },
        existing_trips=[_sample_trip("u1", "2026-11-15", 18.601, 72.701)],
        contributor_id="u1",
        now=now,
    )
    assert conflict_and_cap["recommended_status"] == "flagged"
    assert "departure_time_date_mismatch" in conflict_and_cap["soft_flags"]
    assert "boat_capacity_exceeded" in conflict_and_cap["soft_flags"]
    assert "potential_duplicate_same_day_location" in conflict_and_cap["soft_flags"]


def test_ais_absence_never_invalidates_and_points_ignore_catch_quantity():
    xval = cross_validate_trip(
        {"fishing_latitude": 16.9, "fishing_longitude": 73.1},
        gfw_cell_summary={"active_days": 0, "mean_fishing_hours": 0.0},
        nearby_trips=[],
    )
    assert xval["ais_activity_present"] is False
    assert xval["ais_absence_penalty"] is False

    q = compute_data_quality_score({"gps_source": "gps"}, {"soft_flags": []}, xval, contributor_reliability=0.6)
    assert "separate from fishing probability" in q["disclaimer"].lower()

    pts_zero = compute_trip_points({"is_zero_catch": True, "catches": [], "gps_source": "gps"}, verified_trip_count=1)
    pts_heavy = compute_trip_points(
        {"is_zero_catch": False, "catches": [{"species_id": "pomfret_silver", "quantity_kg": 1000}], "gps_source": "gps"},
        verified_trip_count=1,
    )
    assert sum(p["points_awarded"] for p in pts_zero) == sum(p["points_awarded"] for p in pts_heavy) == 25


def test_privacy_map_k_anonymity_delay_and_coarsening():
    now = datetime(2026, 12, 5, 12, 0, tzinfo=timezone.utc)
    old_ts = (now - timedelta(days=10)).isoformat()
    recent_ts = (now - timedelta(hours=12)).isoformat()

    trips = [
        # Cell A: < 5 reports -> suppressed
        _sample_trip("u1", "2026-11-01", 16.92, 73.12, reported_at=old_ts),
        _sample_trip("u2", "2026-11-02", 16.93, 73.13, reported_at=old_ts),
        # Cell B: 5 reports from 3 contributors, all >72h old -> published coarsened
        _sample_trip("u1", "2026-11-01", 17.85, 72.90, reported_at=old_ts),
        _sample_trip("u2", "2026-11-02", 17.86, 72.91, is_zero=True, reported_at=old_ts),
        _sample_trip("u3", "2026-11-03", 17.87, 72.92, reported_at=old_ts),
        _sample_trip("u1", "2026-11-04", 17.88, 72.93, reported_at=old_ts),
        _sample_trip("u2", "2026-11-05", 17.89, 72.94, reported_at=old_ts),
        # Cell C: 5 reports from 3 contributors, but <72h old -> delayed
        _sample_trip("u1", "2026-12-05", 18.85, 72.60, reported_at=recent_ts),
        _sample_trip("u2", "2026-12-05", 18.86, 72.61, reported_at=recent_ts),
        _sample_trip("u3", "2026-12-05", 18.87, 72.62, reported_at=recent_ts),
        _sample_trip("u4", "2026-12-05", 18.88, 72.63, reported_at=recent_ts),
        _sample_trip("u5", "2026-12-05", 18.89, 72.64, reported_at=recent_ts),
    ]
    agg = aggregate_community_map_cells(trips, min_reports=5, min_contributors=3, delay_hours=72, now=now)
    assert agg["published_cell_count"] == 1
    assert agg["delayed_pending_privacy_window_count"] == 5
    cell = agg["cells"][0]
    assert cell["observation_band"] == "5-9"
    assert cell["latest_observation_month"] == "2026-11"
    assert "observation_count" not in cell
    assert "unique_contributors" not in cell
    assert "zero_catch_count" not in cell
    assert "contributor_id" not in cell


def test_ml_reliability_three_axis_eval_and_strict_promotion_gate(tmp_path):
    # Create 60 verified records across 6 contributors & 3 regions — must FAIL the hardened 300/20/20 gate!
    rng = np.random.default_rng(7)
    records = []
    coords = [(16.10, 73.30), (16.90, 73.10), (18.60, 72.70)]
    for i in range(60):
        c_idx = i % 6
        lat, lon = coords[i % 3]
        month = (i % 6) + 1
        day = (i // 6) + 1
        records.append(
            _sample_trip(
                contributor_id=f"c_{c_idx}",
                trip_date=f"2024-{month:02d}-{day:02d}",
                lat=lat + 0.01 * (i % 2),
                lon=lon,
                is_zero=(i % 4 == 0),
                qty=float(20 + rng.integers(5, 60)),
                duration=4.0,
                boat="motorized_small" if i % 2 == 0 else "mechanized_trawler",
                method="gillnet" if i % 2 == 0 else "trawl",
            )
        )
    # Near-duplicate from c_0 on adjacent day/cell should be filtered cleanly
    records.append(_sample_trip("c_0", "2024-01-02", 16.11, 73.31, qty=35.0))

    out = build_community_ml_dataset(records, ocean_cache_dir=None, out_dir=tmp_path, dataset_version="vaudit")
    df = out["dataframe"]
    manifest = out["manifest"]
    assert manifest["near_duplicates_dropped"] >= 1
    assert (tmp_path / "community_dataset_vaudit.parquet").exists()

    eval_res = run_experimental_cpue_evaluation(
        df,
        manifest["bias_and_coverage"],
        dataset_version=manifest["dataset_version"],
        dataset_sha256=manifest["parquet_sha256"],
    )
    assert eval_res["status"] == "EVALUATED"
    assert eval_res["operating_mode"] == "EXPERIMENTAL_MODE"
    assert eval_res["promotion_gate"]["approved"] is False
    assert eval_res["promotion_gate"]["fallback_to_baseline"] is True
    assert eval_res["promotion_gate"]["fallback_model_version"] == "Phase4_SpatioOcean_v1"
    assert "mae_delta_ci95_upper" in eval_res["experimental_eval"]
    assert "binary_ece" in eval_res["experimental_eval"]
    assert eval_res["experimental_eval"]["temporal_holdout_cpue_mae"] is not None

    # Explicit confirmation that statistically insignificant / small dataset is blocked
    gate_50 = check_model_promotion_gate(
        {"cpue_mae": 10.0, "temporal_holdout_cpue_mae": 10.0},
        {"cpue_mae": 9.5, "mae_delta_ci95_upper": 0.2, "regions_improved": 2, "binary_ece": 0.04, "temporal_holdout_cpue_mae": 9.5},
        {"total_verified": 50, "unique_contributors_verified": 5, "spatial_coverage_sufficient_cells": 10, "monthly_distribution": {"2024-01": 50}, "bias_alerts": []},
    )
    assert gate_50["approved"] is False
    assert len(gate_50["blocking_reasons"]) >= 5
