"""
MatsyaAI Community Intelligence Network — Isolated Dataset Preparation Pipeline.

Transforms immutable verified community observations into versioned ML datasets
with four separate targets:
  - Target A: `target_community_activity` (1 when a verified fishing trip occurred;
    missing grid-days are NEVER fabricated as 0)
  - Target B: `target_community_effort_hours` (verified fishing duration hours)
  - Target C: `target_cpue_kg_per_hour` (Total catch kg / Fishing hours; 0.0 for zero-catch trips)
  - Target D: `target_species_<id>` multi-label species occurrence indicators

Original community records remain untouched and unverified or non-consented records
are strictly excluded.
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import numpy as np
import pandas as pd

from backend.app.ml.config import OCEAN_CACHE_DIR
from backend.app.services.community.validation import (
    MAHARASHTRA_SPECIES,
    compute_bias_and_coverage_metrics,
    district_band_for_latitude,
    haversine_km,
    snap_to_grid_cell,
)

DATASET_SCHEMA_VERSION = "community_ml_v2"


def _load_latest_causal_ocean_table(ocean_cache_dir: Optional[Path]) -> Dict[str, pd.DataFrame]:
    """Load cached bathymetry, daily SST, and daily Chl-a tables if present."""
    cache = Path(ocean_cache_dir or OCEAN_CACHE_DIR)
    out: Dict[str, pd.DataFrame] = {}
    if not cache.exists():
        return out

    bathy_path = cache / "gebco_bathymetry_grid.parquet"
    if bathy_path.exists():
        out["bathy"] = pd.read_parquet(bathy_path)

    sst_files = sorted(cache.glob("sst_*.parquet"))
    if sst_files:
        sst = pd.concat([pd.read_parquet(f) for f in sst_files], ignore_index=True)
        sst["observation_date"] = pd.to_datetime(sst["observation_date"])
        out["sst"] = sst.sort_values(["grid_cell_id", "observation_date"])

    chl_files = sorted(cache.glob("chla_*.parquet"))
    if chl_files:
        chl = pd.concat([pd.read_parquet(f) for f in chl_files], ignore_index=True)
        chl["observation_date"] = pd.to_datetime(chl["observation_date"])
        out["chla"] = chl.sort_values(["grid_cell_id", "observation_date"])

    return out


def _lookup_causal_ocean_value(
    df_env: Optional[pd.DataFrame],
    cell_id: str,
    trip_dt: pd.Timestamp,
    col: str,
    max_lookback_days: int = 14,
) -> float:
    if df_env is None or df_env.empty or col not in df_env.columns:
        return float("nan")
    sub = df_env[(df_env["grid_cell_id"] == cell_id) & (df_env["observation_date"] <= trip_dt)]
    if sub.empty:
        return float("nan")
    latest = sub.iloc[-1]
    if (trip_dt - pd.Timestamp(latest["observation_date"])).days > max_lookback_days:
        return float("nan")
    val = latest[col]
    return float(val) if pd.notna(val) else float("nan")


def build_community_ml_dataset(
    records: Sequence[Dict[str, Any]],
    ocean_cache_dir: Optional[Path] = None,
    out_dir: Optional[Path] = None,
    dataset_version: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Prepare a clean, versioned, leak-free experimental community ML dataset from
    verified & ML-consented community trip exports.
    """
    eligible_raw: List[Dict[str, Any]] = []
    excluded_counts = {"unverified": 0, "no_ml_consent": 0, "deleted": 0, "invalid": 0}

    for r in records:
        if r.get("is_deleted"):
            excluded_counts["deleted"] += 1
            continue
        if r.get("verification_status") != "verified":
            excluded_counts["unverified"] += 1
            continue
        contrib = r.get("contributor") or {}
        if contrib and contrib.get("consent_ml_training") is False:
            excluded_counts["no_ml_consent"] += 1
            continue
        dur = float(r.get("fishing_duration_hours") or 0.0)
        if dur <= 0.0:
            excluded_counts["invalid"] += 1
            continue
        eligible_raw.append(r)

    # Deduplicate same contributor + same trip_date + same grid_cell_id AND filter near-duplicates (<=1d, <=5km)
    dedup_map: Dict[tuple, Dict[str, Any]] = {}
    duplicate_conflicts_dropped = 0
    for r in eligible_raw:
        lat = float(r["fishing_latitude"])
        lon = float(r["fishing_longitude"])
        cell_id, c_lat, c_lon = snap_to_grid_cell(lat, lon)
        key = (r.get("contributor_id"), str(r.get("trip_date"))[:10], cell_id)
        prev = dedup_map.get(key)
        if prev is None:
            dedup_map[key] = {**r, "grid_cell_id": cell_id, "_c_lat": c_lat, "_c_lon": c_lon}
        else:
            duplicate_conflicts_dropped += 1
            if float(r.get("quality_score") or 0.0) > float(prev.get("quality_score") or 0.0):
                dedup_map[key] = {**r, "grid_cell_id": cell_id, "_c_lat": c_lat, "_c_lon": c_lon}

    near_duplicates_dropped = 0
    clean_records: List[Dict[str, Any]] = []
    by_contrib_kept: Dict[str, List[Dict[str, Any]]] = {}
    for rec in sorted(
        dedup_map.values(),
        key=lambda x: (str(x.get("trip_date"))[:10], -float(x.get("quality_score") or 0.0)),
    ):
        cid = str(rec.get("contributor_id") or "")
        td = pd.Timestamp(str(rec["trip_date"])[:10])
        lat = float(rec["fishing_latitude"])
        lon = float(rec["fishing_longitude"])
        is_near_dup = False
        for kept in by_contrib_kept.get(cid, []):
            k_td = pd.Timestamp(str(kept["trip_date"])[:10])
            if abs((td - k_td).days) <= 1 and haversine_km(lat, lon, float(kept["fishing_latitude"]), float(kept["fishing_longitude"])) <= 5.0:
                is_near_dup = True
                break
        if is_near_dup:
            near_duplicates_dropped += 1
            continue
        by_contrib_kept.setdefault(cid, []).append(rec)
        clean_records.append(rec)

    bias_stats = compute_bias_and_coverage_metrics(clean_records)

    ocean_tables = _load_latest_causal_ocean_table(ocean_cache_dir)
    bathy_map: Dict[str, Dict[str, float]] = {}
    if "bathy" in ocean_tables and not ocean_tables["bathy"].empty:
        for row in ocean_tables["bathy"].itertuples(index=False):
            bathy_map[str(row.grid_cell_id)] = {
                "depth_m": float(getattr(row, "depth_m", np.nan)),
                "seabed_slope": float(getattr(row, "seabed_slope", np.nan)),
            }

    species_ids = [s["id"] for s in MAHARASHTRA_SPECIES]
    rows: List[Dict[str, Any]] = []
    for r in clean_records:
        trip_dt = pd.Timestamp(str(r["trip_date"])[:10])
        cell_id = r["grid_cell_id"]
        c_lat = float(r["_c_lat"])
        c_lon = float(r["_c_lon"])
        dur = float(r["fishing_duration_hours"])
        is_zero = bool(r.get("is_zero_catch", False))
        total_kg = 0.0 if is_zero else float(r.get("total_catch_kg") or 0.0)
        cpue = 0.0 if is_zero else float(r.get("cpue_kg_per_hour") if r.get("cpue_kg_per_hour") is not None else (total_kg / dur))

        bathy_info = bathy_map.get(cell_id, {})
        sst_val = _lookup_causal_ocean_value(ocean_tables.get("sst"), cell_id, trip_dt, "sst")
        chl_val = _lookup_causal_ocean_value(ocean_tables.get("chla"), cell_id, trip_dt, "chl_a")

        reported_species = {
            c.get("species_id"): float(c.get("quantity_kg") or 0.0)
            for c in (r.get("catches") or [])
            if c.get("species_id")
        }

        row: Dict[str, Any] = {
            "trip_id": r.get("id"),
            "contributor_id": r.get("contributor_id"),
            "trip_date": str(trip_dt.date()),
            "day_of_year": int(trip_dt.dayofyear),
            "month": int(trip_dt.month),
            "grid_cell_id": cell_id,
            "cell_latitude": c_lat,
            "cell_longitude": c_lon,
            "district_band": district_band_for_latitude(float(r["fishing_latitude"])),
            "boat_category": str(r.get("boat_category", "other")),
            "fishing_method": str(r.get("fishing_method", "other")),
            "gps_source": str(r.get("gps_source", "map_manual")),
            "quality_score": float(r.get("quality_score") or 0.5),
            "is_zero_catch": int(is_zero),
            "depth_m": bathy_info.get("depth_m", float("nan")),
            "seabed_slope": bathy_info.get("seabed_slope", float("nan")),
            "sst": sst_val,
            "chl_a": chl_val,
            # Four separate targets (Target A, B, C, D)
            "target_community_activity": 1,
            "target_community_effort_hours": round(dur, 4),
            "target_cpue_kg_per_hour": round(cpue, 4),
        }
        for sp_id in species_ids:
            row[f"target_species_{sp_id}"] = int((not is_zero) and reported_species.get(sp_id, 0.0) > 0.0)
        rows.append(row)

    df = pd.DataFrame(rows)
    version = dataset_version or datetime.now(timezone.utc).strftime("v%Y%m%dT%H%M%SZ")

    manifest: Dict[str, Any] = {
        "schema_version": DATASET_SCHEMA_VERSION,
        "dataset_version": version,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "eligible_verified_rows": len(df),
        "excluded_counts": excluded_counts,
        "duplicate_conflicts_dropped": duplicate_conflicts_dropped,
        "near_duplicates_dropped": near_duplicates_dropped,
        "missingness_rates": (
            {c: round(float(df[c].isna().mean()), 4) for c in ("depth_m", "seabed_slope", "sst", "chl_a") if c in df.columns}
            if not df.empty
            else {}
        ),
        "targets": {
            "A_activity": "target_community_activity",
            "B_effort": "target_community_effort_hours",
            "C_cpue": "target_cpue_kg_per_hour",
            "D_species_prefix": "target_species_",
        },
        "bias_and_coverage": bias_stats,
        "missing_data_policy": "Missing cell-days are never inferred as zero fishing activity; zero-catch trips retain activity=1 and cpue=0.0.",
        "parquet_path": None,
        "parquet_sha256": None,
    }

    if out_dir is not None:
        out_path = Path(out_dir)
        out_path.mkdir(parents=True, exist_ok=True)
        pq_file = out_path / f"community_dataset_{version}.parquet"
        df.to_parquet(pq_file, index=False)
        sha = hashlib.sha256(pq_file.read_bytes()).hexdigest()
        manifest["parquet_path"] = str(pq_file)
        manifest["parquet_sha256"] = sha
        (out_path / f"community_manifest_{version}.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    return {"dataframe": df, "manifest": manifest}
