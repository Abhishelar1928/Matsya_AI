"""
MatsyaAI Community Intelligence Network — Validation, Cross-Validation,
Data Quality Scoring, Bias Detection, Privacy-Aware Map Aggregation, & Points.

This module is pure Python (+ optional pandas/numpy/global_land_mask) so it can
be imported identically by the FastAPI API, offline verification scripts, ML
pipelines, and unit tests.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
import math
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

try:
    from global_land_mask import globe
except ImportError:
    globe = None


GRID_RESOLUTION = 0.25
MAHARASHTRA_BBOX = {
    "min_lat": 14.5,
    "max_lat": 21.0,
    "min_lon": 70.5,
    "max_lon": 74.5,
}
PLAUSIBLE_MAX_CPUE_KG_PER_HR = 250.0
TOTAL_CANONICAL_GRID_CELLS = 97

FISHING_METHODS = [
    "gillnet",
    "trawl",
    "purse_seine",
    "hook_and_line",
    "dolnet",
    "longline",
    "cast_net",
    "other",
]

BOAT_CATEGORIES = [
    "motorized_small",
    "mechanized_trawler",
    "non_motorized",
    "deep_sea_vessel",
]

BOAT_CAPACITY_MAX_KG: Dict[str, float] = {
    "non_motorized": 300.0,
    "motorized_small": 1500.0,
    "mechanized_trawler": 6000.0,
    "deep_sea_vessel": 12000.0,
}

MAHARASHTRA_SPECIES: List[Dict[str, Any]] = [
    {"id": "pomfret_silver", "scientific_name": "Pampus argenteus", "english_name": "Silver Pomfret", "marathi_name": "पापलेट (सफेद)", "category": "pelagic", "plausible_max_kg_per_trip": 1500.0},
    {"id": "pomfret_black", "scientific_name": "Parastromateus niger", "english_name": "Black Pomfret", "marathi_name": "हलवा", "category": "pelagic", "plausible_max_kg_per_trip": 1500.0},
    {"id": "bombay_duck", "scientific_name": "Harpadon nehereus", "english_name": "Bombay Duck", "marathi_name": "बोंबील", "category": "pelagic", "plausible_max_kg_per_trip": 2500.0},
    {"id": "mackerel", "scientific_name": "Rastrelliger kanagurta", "english_name": "Indian Mackerel", "marathi_name": "बांगडा", "category": "pelagic", "plausible_max_kg_per_trip": 3000.0},
    {"id": "sardine", "scientific_name": "Sardinella longiceps", "english_name": "Oil Sardine", "marathi_name": "तारली", "category": "pelagic", "plausible_max_kg_per_trip": 4000.0},
    {"id": "prawn", "scientific_name": "Penaeus / Metapenaeus spp.", "english_name": "Prawn / Shrimp", "marathi_name": "कोळंबी", "category": "crustacean", "plausible_max_kg_per_trip": 1200.0},
    {"id": "surmai", "scientific_name": "Scomberomorus commerson", "english_name": "Kingfish / Surmai", "marathi_name": "सुरमई", "category": "pelagic", "plausible_max_kg_per_trip": 1500.0},
    {"id": "rawas", "scientific_name": "Eleutheronema tetradactylum", "english_name": "Indian Salmon (Rawas)", "marathi_name": "रावस", "category": "demersal", "plausible_max_kg_per_trip": 800.0},
    {"id": "ghol", "scientific_name": "Protonibea diacanthus", "english_name": "Blackspotted Croaker (Ghol)", "marathi_name": "घोळ", "category": "demersal", "plausible_max_kg_per_trip": 800.0},
    {"id": "koth", "scientific_name": "Otolithoides biauritus", "english_name": "Croaker (Koth / Dhoma)", "marathi_name": "ढोमा / कोथ", "category": "demersal", "plausible_max_kg_per_trip": 1500.0},
    {"id": "squid", "scientific_name": "Uroteuthis duvaucelii", "english_name": "Squid", "marathi_name": "माकूळ", "category": "cephalopod", "plausible_max_kg_per_trip": 1500.0},
    {"id": "cuttlefish", "scientific_name": "Sepia pharaonis", "english_name": "Cuttlefish", "marathi_name": "गोट्या माकूळ", "category": "cephalopod", "plausible_max_kg_per_trip": 1200.0},
    {"id": "tuna", "scientific_name": "Thunnus / Katsuwonus spp.", "english_name": "Yellowfin / Skipjack Tuna", "marathi_name": "कुपा", "category": "pelagic", "plausible_max_kg_per_trip": 3000.0},
    {"id": "ribbonfish", "scientific_name": "Trichiurus lepturus", "english_name": "Ribbonfish", "marathi_name": "वागटी / बाला", "category": "demersal", "plausible_max_kg_per_trip": 3000.0},
    {"id": "lobster", "scientific_name": "Panulirus polyphagus", "english_name": "Spiny Lobster", "marathi_name": "शेवंड", "category": "crustacean", "plausible_max_kg_per_trip": 400.0},
    {"id": "other", "scientific_name": "Unclassified", "english_name": "Other / Mixed Catch", "marathi_name": "इतर", "category": "other", "plausible_max_kg_per_trip": 5000.0},
]

SPECIES_BY_ID: Dict[str, Dict[str, Any]] = {s["id"]: s for s in MAHARASHTRA_SPECIES}

DEFAULT_POINTS_CONFIG = {
    "completed_trip": 10,
    "catch_or_zero_detail": 5,
    "gps_supported": 10,
    "photo_evidence": 5,
    "consistency_bonus": 10,
    "consistency_min_verified_trips": 3,
}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2.0) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2.0) ** 2
    )
    return r * 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


def snap_to_grid_cell(latitude: float, longitude: float, resolution: float = GRID_RESOLUTION) -> Tuple[str, float, float]:
    """Snap WGS84 point to canonical MatsyaAI 0.25-deg grid cell ID and centroid."""
    lat_base = math.floor(latitude / resolution) * resolution
    lon_base = math.floor(longitude / resolution) * resolution
    cell_id = f"cell_{lat_base:.2f}_{lon_base:.2f}_{resolution}"
    centroid_lat = round(lat_base + resolution / 2.0, 4)
    centroid_lon = round(lon_base + resolution / 2.0, 4)
    return cell_id, centroid_lat, centroid_lon


def district_band_for_latitude(lat: float) -> str:
    if lat < 16.5:
        return "Sindhudurg"
    if lat < 17.5:
        return "Ratnagiri"
    if lat < 18.5:
        return "Raigad"
    if lat < 19.4:
        return "Mumbai/Thane"
    return "Palghar"


def _parse_iso_datetime(val: Any) -> Optional[datetime]:
    if val is None or val == "":
        return None
    if isinstance(val, datetime):
        return val if val.tzinfo else val.replace(tzinfo=timezone.utc)
    try:
        dt = datetime.fromisoformat(str(val).replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _parse_iso_date(val: Any) -> Optional[date]:
    if val is None or val == "":
        return None
    if isinstance(val, date) and not isinstance(val, datetime):
        return val
    try:
        return date.fromisoformat(str(val)[:10])
    except Exception:
        return None


def validate_trip_submission(
    payload: Dict[str, Any],
    existing_trips: Optional[Sequence[Dict[str, Any]]] = None,
    contributor_id: Optional[str] = None,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """
    Automatic validation for a fisherman trip submission.
    Returns hard_errors (reject HTTP 422), soft_flags (set initial status='flagged' for admin inspection),
    derived grid cell + catch totals + CPUE, and recommended initial status ('pending' or 'flagged').
    """
    ref_now = now or datetime.now(timezone.utc)
    hard_errors: List[str] = []
    soft_flags: List[str] = []

    lat = payload.get("fishing_latitude")
    lon = payload.get("fishing_longitude")
    if lat is None or lon is None or not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
        hard_errors.append("Valid fishing_latitude and fishing_longitude are required.")
        lat_f, lon_f = 0.0, 0.0
    else:
        lat_f, lon_f = float(lat), float(lon)
        if not (-90.0 <= lat_f <= 90.0 and -180.0 <= lon_f <= 180.0):
            hard_errors.append("Coordinates are outside valid WGS84 range.")
        elif not (
            MAHARASHTRA_BBOX["min_lat"] <= lat_f <= MAHARASHTRA_BBOX["max_lat"]
            and MAHARASHTRA_BBOX["min_lon"] <= lon_f <= MAHARASHTRA_BBOX["max_lon"]
        ):
            soft_flags.append("outside_maharashtra_region")

        if globe is not None and -90.0 <= lat_f <= 90.0 and -180.0 <= lon_f <= 180.0:
            try:
                if globe.is_land(lat_f, lon_f):
                    soft_flags.append("coordinate_on_land_mask")
            except Exception:
                pass

    trip_dt = _parse_iso_date(payload.get("trip_date"))
    if trip_dt is None:
        hard_errors.append("Valid trip_date (YYYY-MM-DD) is required.")
    else:
        if trip_dt > ref_now.date():
            hard_errors.append("trip_date cannot be in the future.")
        elif (ref_now.date() - trip_dt).days > 365 * 3:
            soft_flags.append("older_than_3_years")

    dep_time = _parse_iso_datetime(payload.get("departure_time"))
    ret_time = _parse_iso_datetime(payload.get("return_time"))
    if dep_time and dep_time > ref_now:
        hard_errors.append("departure_time cannot be in the future.")
    if ret_time and ret_time > ref_now:
        hard_errors.append("return_time cannot be in the future.")
    if dep_time and ret_time and ret_time < dep_time:
        hard_errors.append("return_time cannot be earlier than departure_time.")
    if dep_time and trip_dt is not None and abs((dep_time.date() - trip_dt).days) > 1:
        soft_flags.append("departure_time_date_mismatch")

    dur = payload.get("fishing_duration_hours")
    if dur is None or not isinstance(dur, (int, float)) or float(dur) <= 0.0:
        hard_errors.append("fishing_duration_hours must be positive.")
        dur_f = 0.0
    else:
        dur_f = float(dur)
        if dur_f > 168.0:
            hard_errors.append("fishing_duration_hours cannot exceed 168 hours.")
        elif dur_f > 48.0:
            soft_flags.append("unusually_long_trip_duration")
        if dep_time and ret_time:
            elapsed_h = max(0.0, (ret_time - dep_time).total_seconds() / 3600.0)
            if elapsed_h > 0.0 and dur_f > elapsed_h + 0.5:
                soft_flags.append("duration_exceeds_departure_return_window")

    dep_loc = str(payload.get("departure_location") or "").strip()
    if not dep_loc:
        hard_errors.append("departure_location is required.")

    method = str(payload.get("fishing_method") or "").strip().lower()
    if method not in FISHING_METHODS:
        hard_errors.append(f"fishing_method must be one of: {', '.join(FISHING_METHODS)}.")

    boat_cat = str(payload.get("boat_category") or "").strip().lower()
    if boat_cat not in BOAT_CATEGORIES:
        hard_errors.append(f"boat_category must be one of: {', '.join(BOAT_CATEGORIES)}.")

    is_zero = bool(payload.get("is_zero_catch", False))
    catches = payload.get("catches") or []
    total_catch_kg = 0.0
    if is_zero:
        if any(float(c.get("quantity_kg", 0.0) or 0.0) > 0.0 for c in catches):
            hard_errors.append("Zero-catch trips cannot contain positive catch quantities.")
    else:
        if not catches:
            hard_errors.append("Provide at least one species catch or explicitly select zero-catch.")
        for item in catches:
            sp_id = str(item.get("species_id") or "")
            qty = item.get("quantity_kg")
            if sp_id not in SPECIES_BY_ID:
                hard_errors.append(f"Unknown species_id: {sp_id}.")
                continue
            if qty is None or not isinstance(qty, (int, float)) or float(qty) <= 0.0:
                hard_errors.append(f"Catch quantity for {sp_id} must be greater than 0 kg.")
                continue
            qty_f = float(qty)
            total_catch_kg += qty_f
            max_plausible = float(SPECIES_BY_ID[sp_id]["plausible_max_kg_per_trip"])
            if qty_f > max_plausible:
                soft_flags.append(f"implausible_species_quantity:{sp_id}")

    cpue = (total_catch_kg / dur_f) if dur_f > 0.0 else 0.0
    if not is_zero and dur_f > 0.0 and cpue > PLAUSIBLE_MAX_CPUE_KG_PER_HR:
        soft_flags.append("implausible_cpue_rate")
    if boat_cat == "non_motorized" and dur_f > 18.0:
        soft_flags.append("non_motorized_long_duration")
    max_boat_kg = BOAT_CAPACITY_MAX_KG.get(boat_cat)
    if not is_zero and max_boat_kg is not None and total_catch_kg > max_boat_kg:
        soft_flags.append("boat_capacity_exceeded")

    # Duplicate check against existing trips
    client_sub_id = str(payload.get("client_submission_id") or "").strip()
    is_duplicate_client_id = False
    if existing_trips and trip_dt is not None:
        for prev in existing_trips:
            if prev.get("is_deleted"):
                continue
            if client_sub_id and prev.get("client_submission_id") == client_sub_id:
                is_duplicate_client_id = True
                break
            same_user = contributor_id and prev.get("contributor_id") == contributor_id
            prev_dt = _parse_iso_date(prev.get("trip_date"))
            if same_user and prev_dt == trip_dt:
                p_lat = prev.get("fishing_latitude")
                p_lon = prev.get("fishing_longitude")
                if isinstance(p_lat, (int, float)) and isinstance(p_lon, (int, float)):
                    if haversine_km(lat_f, lon_f, float(p_lat), float(p_lon)) <= 2.0:
                        soft_flags.append("potential_duplicate_same_day_location")
                        break

    grid_cell_id, _, _ = snap_to_grid_cell(lat_f, lon_f)
    recommended_status = "flagged" if soft_flags else "pending"
    return {
        "valid": len(hard_errors) == 0,
        "hard_errors": hard_errors,
        "soft_flags": sorted(set(soft_flags)),
        "recommended_status": recommended_status,
        "is_duplicate_client_id": is_duplicate_client_id,
        "grid_cell_id": grid_cell_id,
        "total_catch_kg": round(total_catch_kg, 3),
        "cpue_kg_per_hour": round(cpue, 4),
    }


def cross_validate_trip(
    trip: Dict[str, Any],
    gfw_cell_summary: Optional[Dict[str, Any]] = None,
    nearby_trips: Optional[Sequence[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Compare a submitted trip against historical AIS/GFW patterns and nearby verified
    community reports.

    SCIENTIFIC RULE: AIS absence NEVER automatically invalidates or rejects a report,
    because small motorized and non-motorized Maharashtra vessels rarely carry AIS.
    """
    lat = float(trip.get("fishing_latitude", 0.0))
    lon = float(trip.get("fishing_longitude", 0.0))
    grid_id = trip.get("grid_cell_id") or snap_to_grid_cell(lat, lon)[0]

    gfw_days_active = int((gfw_cell_summary or {}).get("active_days", 0))
    gfw_mean_hours = float((gfw_cell_summary or {}).get("mean_fishing_hours", 0.0))
    ais_activity_present = gfw_days_active > 0 or gfw_mean_hours > 0.0

    nearby_verified = 0
    for other in nearby_trips or []:
        if other.get("id") == trip.get("id") or other.get("verification_status") != "verified":
            continue
        o_lat = other.get("fishing_latitude")
        o_lon = other.get("fishing_longitude")
        if isinstance(o_lat, (int, float)) and isinstance(o_lon, (int, float)):
            if haversine_km(lat, lon, float(o_lat), float(o_lon)) <= 35.0:
                nearby_verified += 1

    if ais_activity_present and nearby_verified > 0:
        corroboration = "ais_and_community_corroborated"
    elif ais_activity_present:
        corroboration = "historical_ais_present"
    elif nearby_verified > 0:
        corroboration = "nearby_community_corroborated"
    else:
        corroboration = "artisanal_no_ais_uncorroborated"

    return {
        "grid_cell_id": grid_id,
        "ais_activity_present": ais_activity_present,
        "ais_absence_penalty": False,
        "ais_note": (
            "AIS presence corroborates commercial traffic."
            if ais_activity_present
            else "No AIS traffic recorded in cell; valid small-scale boats commonly lack AIS."
        ),
        "nearby_verified_reports_35km": nearby_verified,
        "corroboration_status": corroboration,
    }


def compute_data_quality_score(
    trip: Dict[str, Any],
    validation_res: Dict[str, Any],
    cross_val: Dict[str, Any],
    contributor_reliability: float = 0.5,
    has_photo: bool = False,
) -> Dict[str, Any]:
    """
    Compute data-quality assessment score in [0, 1].
    Strictly an assessment of observation completeness & plausibility —
    NOT a fishing probability and NOT proof that a report is true.
    """
    gps_src = str(trip.get("gps_source", "map_manual"))
    acc = trip.get("gps_accuracy_m")
    if gps_src == "gps" and (acc is None or float(acc) <= 100.0):
        gps_score = 1.0
    elif gps_src == "gps":
        gps_score = 0.75
    else:
        gps_score = 0.55

    obs = trip.get("observation") or {}
    optional_fields = [
        trip.get("return_location"),
        trip.get("departure_time"),
        trip.get("return_time"),
        obs.get("sea_condition"),
        obs.get("water_appearance"),
        obs.get("weather_condition"),
        obs.get("wind_condition"),
    ]
    filled = sum(1 for v in optional_fields if v not in (None, ""))
    completeness_score = 0.4 + 0.5 * (filled / len(optional_fields)) + (0.1 if has_photo else 0.0)
    completeness_score = min(1.0, completeness_score)

    flags = validation_res.get("soft_flags") or []
    plausibility_score = max(0.0, 1.0 - 0.25 * len(flags))

    rel = max(0.0, min(1.0, float(contributor_reliability)))
    corrob_bonus = 0.1 if cross_val.get("ais_activity_present") or cross_val.get("nearby_verified_reports_35km", 0) > 0 else 0.0

    quality = (
        0.30 * gps_score
        + 0.25 * completeness_score
        + 0.25 * plausibility_score
        + 0.20 * rel
        + corrob_bonus * 0.5
    )
    quality = round(max(0.0, min(1.0, quality)), 4)

    return {
        "quality_score": quality,
        "components": {
            "gps_provenance": round(gps_score, 3),
            "completeness": round(completeness_score, 3),
            "plausibility": round(plausibility_score, 3),
            "contributor_reliability": round(rel, 3),
        },
        "disclaimer": (
            "Quality score assesses observation completeness and plausibility only; "
            "it is separate from fishing probability and does not prove ground truth."
        ),
    }


def compute_trip_points(
    trip: Dict[str, Any],
    verified_trip_count: int = 0,
    has_photo: bool = False,
    config: Optional[Dict[str, int]] = None,
) -> List[Dict[str, Any]]:
    """
    Compute non-quantity-based contribution point awards for a verified trip.
    Zero-catch reports receive the exact same catch-detail award as positive catches
    so contributors never have an incentive to exaggerate or avoid zero-catch logging.
    """
    cfg = {**DEFAULT_POINTS_CONFIG, **(config or {})}
    awards: List[Dict[str, Any]] = [
        {
            "reason_code": "trip_completed",
            "points_awarded": int(cfg["completed_trip"]),
            "reason": "Verified trip observation",
        }
    ]
    catches = trip.get("catches") or []
    if trip.get("is_zero_catch") or len(catches) > 0:
        awards.append(
            {
                "reason_code": "catch_detail",
                "points_awarded": int(cfg["catch_or_zero_detail"]),
                "reason": "Zero-catch or species catch documentation"
                if trip.get("is_zero_catch")
                else "Species catch documentation",
            }
        )
    if str(trip.get("gps_source")) == "gps":
        awards.append(
            {
                "reason_code": "gps_supported",
                "points_awarded": int(cfg["gps_supported"]),
                "reason": "GPS-supported fishing location",
            }
        )
    if has_photo:
        awards.append(
            {
                "reason_code": "photo_evidence",
                "points_awarded": int(cfg["photo_evidence"]),
                "reason": "Photographic catch/sea evidence",
            }
        )
    if verified_trip_count >= int(cfg["consistency_min_verified_trips"]):
        awards.append(
            {
                "reason_code": "consistent_contributor",
                "points_awarded": int(cfg["consistency_bonus"]),
                "reason": "Consistent verified contributor bonus",
            }
        )
    return awards


def compute_bias_and_coverage_metrics(
    trips: Sequence[Dict[str, Any]],
    total_grid_cells: int = TOTAL_CANONICAL_GRID_CELLS,
    experimental_eval_ready: bool = False,
    promotion_approved: bool = False,
) -> Dict[str, Any]:
    """
    Compute dataset reliability, sampling bias indicators, regional/monthly coverage,
    and Safe Operating Mode (`BASELINE_MODE`, `EXPERIMENTAL_MODE`, `COMMUNITY_ENHANCED_MODE`).
    """
    active_trips = [t for t in trips if not t.get("is_deleted")]
    verified = [t for t in active_trips if t.get("verification_status") == "verified"]
    pending = [t for t in active_trips if t.get("verification_status") == "pending"]
    flagged = [t for t in active_trips if t.get("verification_status") == "flagged"]
    rejected = [t for t in active_trips if t.get("verification_status") == "rejected"]

    unique_contributors_all = len({t["contributor_id"] for t in active_trips if t.get("contributor_id")})
    unique_contributors_verified = len({t["contributor_id"] for t in verified if t.get("contributor_id")})

    cell_counts: Counter = Counter()
    region_counts: Counter = Counter()
    month_counts: Counter = Counter()
    method_counts: Counter = Counter()
    boat_counts: Counter = Counter()
    contributor_counts: Counter = Counter()

    for t in verified:
        cell_id = t.get("grid_cell_id") or snap_to_grid_cell(float(t["fishing_latitude"]), float(t["fishing_longitude"]))[0]
        cell_counts[cell_id] += 1
        region_counts[district_band_for_latitude(float(t["fishing_latitude"]))] += 1
        td = str(t.get("trip_date") or "")[:7]
        if td:
            month_counts[td] += 1
        method_counts[str(t.get("fishing_method", "unknown"))] += 1
        boat_counts[str(t.get("boat_category", "unknown"))] += 1
        if t.get("contributor_id"):
            contributor_counts[t["contributor_id"]] += 1

    n_ver = len(verified)
    cells_with_obs = len(cell_counts)
    cells_sufficient = sum(1 for c in cell_counts.values() if c >= 3)
    cells_insufficient = max(0, total_grid_cells - cells_sufficient)
    spatial_coverage_pct = round(cells_with_obs / max(1, total_grid_cells) * 100.0, 2)

    zero_catch_count = sum(1 for t in verified if t.get("is_zero_catch"))
    zero_catch_ratio = round(zero_catch_count / max(1, n_ver), 4) if n_ver > 0 else 0.0

    # Contributor concentration (top-1 & HHI)
    if n_ver > 0 and contributor_counts:
        sorted_c = [cnt for _, cnt in contributor_counts.most_common()]
        top1_share = round(sorted_c[0] / n_ver, 4)
        top3_share = round(sum(sorted_c[:3]) / n_ver, 4)
        hhi = round(sum((c / n_ver) ** 2 for c in sorted_c), 4)
    else:
        top1_share, top3_share, hhi = 0.0, 0.0, 0.0

    bias_alerts: List[str] = []
    if n_ver == 0:
        bias_alerts.append("no_verified_community_data")
    else:
        if n_ver < 50:
            bias_alerts.append("insufficient_verified_sample_size")
        if unique_contributors_verified < 5:
            bias_alerts.append("low_unique_contributor_count")
        if top1_share > 0.45 and unique_contributors_verified > 1:
            bias_alerts.append("high_single_contributor_concentration")
        if region_counts and max(region_counts.values()) / n_ver > 0.65:
            bias_alerts.append("spatial_regional_concentration")
        if n_ver >= 10 and zero_catch_ratio < 0.05:
            bias_alerts.append("possible_success_only_reporting_bias")
        if n_ver >= 10 and zero_catch_ratio > 0.85:
            bias_alerts.append("excessive_zero_catch_dominance")
        if n_ver >= 10 and month_counts and (max(month_counts.values()) / n_ver) > 0.60:
            bias_alerts.append("temporal_single_month_concentration")
        if n_ver >= 10 and (
            (method_counts and (max(method_counts.values()) / n_ver) > 0.85)
            or (boat_counts and (max(boat_counts.values()) / n_ver) > 0.85)
        ):
            bias_alerts.append("single_gear_or_boat_dominance")

    if promotion_approved and n_ver >= 50 and cells_sufficient >= 10 and unique_contributors_verified >= 5:
        operating_mode = "COMMUNITY_ENHANCED_MODE"
        quality_status = "APPROVED_FOR_ENHANCED_MODE"
    elif n_ver >= 20 and unique_contributors_verified >= 3 and experimental_eval_ready:
        operating_mode = "EXPERIMENTAL_MODE"
        quality_status = "EXPERIMENTAL_EVALUATION"
    elif n_ver > 0:
        operating_mode = "BASELINE_MODE"
        quality_status = "INSUFFICIENT_FOR_TRAINING"
    else:
        operating_mode = "BASELINE_MODE"
        quality_status = "NO_VERIFIED_DATA"

    return {
        "total_submitted": len(active_trips),
        "total_verified": n_ver,
        "total_pending": len(pending),
        "total_flagged": len(flagged),
        "total_rejected": len(rejected),
        "unique_contributors_total": unique_contributors_all,
        "unique_contributors_verified": unique_contributors_verified,
        "spatial_coverage_cells": cells_with_obs,
        "spatial_coverage_sufficient_cells": cells_sufficient,
        "spatial_coverage_pct": spatial_coverage_pct,
        "insufficient_observation_cells": cells_insufficient,
        "regional_distribution": dict(sorted(region_counts.items())),
        "monthly_distribution": dict(sorted(month_counts.items())),
        "zero_catch_ratio": zero_catch_ratio,
        "contributor_concentration": {
            "top1_share": top1_share,
            "top3_share": top3_share,
            "hhi": hhi,
        },
        "fishing_method_distribution": dict(sorted(method_counts.items())),
        "boat_category_distribution": dict(sorted(boat_counts.items())),
        "bias_alerts": bias_alerts,
        "dataset_quality_status": quality_status,
        "operating_mode": operating_mode,
        "baseline_model_active": operating_mode != "COMMUNITY_ENHANCED_MODE",
    }


def _format_observation_band(count: int) -> str:
    if count >= 25:
        return "25+"
    if count >= 10:
        return "10-24"
    if count >= 5:
        return "5-9"
    return "3-4"


def aggregate_community_map_cells(
    trips: Sequence[Dict[str, Any]],
    min_reports: int = 5,
    min_contributors: int = 3,
    delay_hours: int = 72,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """
    Build privacy-aware, 0.25-deg k-anonymous & temporally delayed community map aggregates
    strictly from `verified` trips.
    Protections against reconstruction / differencing attacks:
    - Enforces hard k-anonymity floor (min_reports >= 3, min_contributors >= 2; default 5 / 3)
    - Suppresses recent reports within `delay_hours` (default 72h)
    - Publishes banded counts (`observation_band`), rounded CPUE (nearest 1.0 kg/h), and month
      granularity (`YYYY-MM`) rather than exact daily timestamps or zero-catch counts.
    """
    eff_min_reports = max(3, int(min_reports))
    eff_min_contributors = max(2, int(min_contributors))
    ref_now = now or datetime.now(timezone.utc)
    cutoff_dt = ref_now - timedelta(hours=max(0, int(delay_hours)))

    grouped: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    delayed_suppressed = 0
    for t in trips:
        if t.get("is_deleted") or t.get("verification_status") != "verified":
            continue
        if delay_hours > 0:
            rep_dt = _parse_iso_datetime(t.get("reported_at"))
            td_dt = _parse_iso_date(t.get("trip_date"))
            if rep_dt is not None and rep_dt > cutoff_dt:
                delayed_suppressed += 1
                continue
            if rep_dt is None and td_dt is not None and td_dt > cutoff_dt.date():
                delayed_suppressed += 1
                continue
        cell_id, _, _ = snap_to_grid_cell(float(t["fishing_latitude"]), float(t["fishing_longitude"]))
        grouped[cell_id].append(t)

    published_cells: List[Dict[str, Any]] = []
    suppressed_cells = 0

    for cell_id, items in sorted(grouped.items()):
        contributors = {i.get("contributor_id") for i in items if i.get("contributor_id")}
        if len(items) < eff_min_reports or len(contributors) < eff_min_contributors:
            suppressed_cells += 1
            continue

        _, c_lat, c_lon = snap_to_grid_cell(float(items[0]["fishing_latitude"]), float(items[0]["fishing_longitude"]))
        cpues = [float(i.get("cpue_kg_per_hour", 0.0) or 0.0) for i in items]
        mean_cpue_rounded = round(sum(cpues) / len(cpues), 0)
        sp_counts: Counter = Counter()
        for i in items:
            for c in i.get("catches") or []:
                en = c.get("species_english") or SPECIES_BY_ID.get(str(c.get("species_id")), {}).get("english_name")
                if en:
                    sp_counts[en] += 1

        latest_month = max(str(i.get("trip_date") or "")[:7] for i in items)
        confidence = "high" if len(items) >= 12 and len(contributors) >= 5 else "moderate"

        published_cells.append(
            {
                "grid_cell_id": cell_id,
                "latitude": c_lat,
                "longitude": c_lon,
                "observation_band": _format_observation_band(len(items)),
                "mean_cpue_kg_per_hour": mean_cpue_rounded,
                "top_species": [name for name, _ in sp_counts.most_common(3)],
                "confidence": confidence,
                "latest_observation_month": latest_month,
                "source_label": "Fisherman-Reported (Aggregated)",
            }
        )

    return {
        "source_type": "community_reported_aggregated",
        "privacy_thresholds": {
            "min_verified_reports": eff_min_reports,
            "min_unique_contributors": eff_min_contributors,
            "temporal_delay_hours": max(0, int(delay_hours)),
        },
        "published_cell_count": len(published_cells),
        "suppressed_insufficient_cell_count": suppressed_cells,
        "delayed_pending_privacy_window_count": delayed_suppressed,
        "cells": published_cells,
    }
