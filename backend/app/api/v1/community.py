"""
MatsyaAI Maharashtra — Community Intelligence Network Endpoints (Fisherman & Public Map).
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import hmac
import json
from pathlib import Path
from typing import Any, Dict, List, Optional
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.core.config import settings
from backend.app.core.database import get_db
from backend.app.core.security import (
    create_access_token,
    hash_password,
    safe_resolve_media_path,
    strip_jpeg_exif,
    verify_password,
)
from backend.app.models.community import (
    CommunityUser,
    ContributionHistory,
    DataVerificationLog,
    FishingCatch,
    FishingTrip,
    TripMedia,
    TripObservation,
)
from backend.app.schemas.community import (
    ConsentUpdateRequest,
    LoginRequest,
    RegisterRequest,
    TripSubmitRequest,
)
from backend.app.services.community.auth_deps import enforce_rate_limit, get_current_user
from backend.app.services.community.validation import (
    MAHARASHTRA_SPECIES,
    SPECIES_BY_ID,
    aggregate_community_map_cells,
    compute_data_quality_score,
    cross_validate_trip,
    snap_to_grid_cell,
    validate_trip_submission,
)

router = APIRouter(prefix="/community", tags=["Community Intelligence"])

MAX_MEDIA_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_MIME_EXT = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}


def _detect_image_mime(data: bytes) -> Optional[str]:
    if len(data) >= 3 and data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if len(data) >= 8 and data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def _user_dict(u: CommunityUser) -> Dict[str, Any]:
    return {
        "id": u.id,
        "username": u.username,
        "role": u.role,
        "display_name": u.display_name,
        "home_district": u.home_district,
        "preferred_language": u.preferred_language,
        "consent_data_collection": u.consent_data_collection,
        "consent_ml_training": u.consent_ml_training,
        "consent_updated_at": u.consent_updated_at.isoformat() if u.consent_updated_at else None,
        "reliability_score": u.reliability_score,
        "created_at": u.created_at.isoformat(),
    }


def _trip_to_dict(trip: FishingTrip, include_coordinates: bool = True) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "id": trip.id,
        "client_submission_id": trip.client_submission_id,
        "contributor_id": trip.contributor_id,
        "trip_date": trip.trip_date.isoformat(),
        "departure_location": trip.departure_location,
        "grid_cell_id": trip.grid_cell_id,
        "gps_source": trip.gps_source,
        "gps_accuracy_m": trip.gps_accuracy_m,
        "return_location": trip.return_location,
        "departure_time": trip.departure_time.isoformat() if trip.departure_time else None,
        "return_time": trip.return_time.isoformat() if trip.return_time else None,
        "fishing_duration_hours": trip.fishing_duration_hours,
        "fishing_method": trip.fishing_method,
        "boat_category": trip.boat_category,
        "is_zero_catch": trip.is_zero_catch,
        "total_catch_kg": trip.total_catch_kg,
        "cpue_kg_per_hour": trip.cpue_kg_per_hour,
        "verification_status": trip.verification_status,
        "quality_score": trip.quality_score,
        "quality_flags": json.loads(trip.quality_flags_json or "[]"),
        "cross_validation": json.loads(trip.cross_validation_json or "{}"),
        "auto_env_context": json.loads(trip.auto_env_context_json or "{}"),
        "version": trip.version,
        "reported_at": trip.reported_at.isoformat(),
        "created_at": trip.created_at.isoformat(),
        "updated_at": trip.updated_at.isoformat(),
        "catches": [
            {
                "id": c.id,
                "species_id": c.species_id,
                "species_english": c.species_english,
                "species_marathi": c.species_marathi,
                "quantity_kg": c.quantity_kg,
                "notes": c.notes,
            }
            for c in (trip.catches or [])
        ],
        "observation": (
            {
                "sea_condition": trip.observation.sea_condition,
                "water_appearance": trip.observation.water_appearance,
                "weather_condition": trip.observation.weather_condition,
                "wind_condition": trip.observation.wind_condition,
                "unusual_observations": trip.observation.unusual_observations,
                "notes": trip.observation.notes,
            }
            if trip.observation
            else None
        ),
        "media": [
            {
                "id": m.id,
                "media_type": m.media_type,
                "file_size_bytes": m.file_size_bytes,
                "uploaded_at": m.uploaded_at.isoformat(),
                "url": f"/api/v1/community/media/{m.id}",
            }
            for m in (trip.media_items or [])
        ],
    }
    if include_coordinates:
        out["fishing_latitude"] = trip.fishing_latitude
        out["fishing_longitude"] = trip.fishing_longitude
    return out


async def _load_trip(db: AsyncSession, trip_id: str) -> Optional[FishingTrip]:
    stmt = (
        select(FishingTrip)
        .options(
            selectinload(FishingTrip.catches),
            selectinload(FishingTrip.observation),
            selectinload(FishingTrip.media_items),
            selectinload(FishingTrip.verification_logs),
        )
        .where(FishingTrip.id == trip_id, FishingTrip.is_deleted.is_(False))
    )
    res = await db.execute(stmt)
    return res.scalar_one_or_none()


@router.get("/species")
async def list_species() -> Dict[str, Any]:
    """Return canonical Maharashtra marine fish species catalogue (EN/MR/Scientific)."""
    return {"species": MAHARASHTRA_SPECIES}


@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
async def register_contributor(
    payload: RegisterRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    enforce_rate_limit(request, auth_endpoint=True)
    if not payload.consent_data_collection:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit data collection consent is required to register as a contributor.",
        )

    existing = await db.execute(select(CommunityUser).where(CommunityUser.username == payload.username.lower()))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username is already registered")

    role = "fisherman"
    if payload.admin_bootstrap_key:
        allow_bootstrap = settings.COMMUNITY_ALLOW_ADMIN_BOOTSTRAP or settings.ENVIRONMENT.lower() == "development"
        if not allow_bootstrap or not hmac.compare_digest(
            payload.admin_bootstrap_key, settings.COMMUNITY_ADMIN_BOOTSTRAP_KEY
        ):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid or disabled administrator bootstrap key")
        role = "admin"

    now = datetime.now(timezone.utc)
    user = CommunityUser(
        id=str(uuid.uuid4()),
        username=payload.username.lower(),
        password_hash=hash_password(payload.password),
        role=role,
        display_name=payload.display_name.strip(),
        home_district=payload.home_district,
        preferred_language=payload.preferred_language,
        consent_data_collection=payload.consent_data_collection,
        consent_ml_training=payload.consent_ml_training,
        consent_updated_at=now,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    token = create_access_token(user.id, user.username, user.role, token_version=user.token_version)
    return {"access_token": token, "token_type": "bearer", "user": _user_dict(user)}


@router.post("/auth/login")
async def login_contributor(
    payload: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    enforce_rate_limit(request, auth_endpoint=True)
    res = await db.execute(
        select(CommunityUser).where(
            CommunityUser.username == payload.username.lower(),
            CommunityUser.is_active.is_(True),
        )
    )
    user = res.scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password")

    token = create_access_token(user.id, user.username, user.role, token_version=user.token_version)
    return {"access_token": token, "token_type": "bearer", "user": _user_dict(user)}


@router.post("/auth/logout")
async def logout_contributor(
    user: CommunityUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Revoke all currently issued tokens for the user by bumping token_version."""
    user.token_version = int(user.token_version) + 1
    await db.commit()
    return {"status": "logged_out", "token_version": user.token_version}


@router.get("/profile")
async def get_profile(
    user: CommunityUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    trips_res = await db.execute(
        select(FishingTrip).where(FishingTrip.contributor_id == user.id, FishingTrip.is_deleted.is_(False))
    )
    trips = trips_res.scalars().all()
    contrib_res = await db.execute(
        select(ContributionHistory).where(ContributionHistory.contributor_id == user.id)
    )
    contribs = contrib_res.scalars().all()

    return {
        "user": _user_dict(user),
        "stats": {
            "total_submissions": len(trips),
            "verified_trips": sum(1 for t in trips if t.verification_status == "verified"),
            "pending_submissions": sum(1 for t in trips if t.verification_status in ("pending", "flagged")),
            "rejected_submissions": sum(1 for t in trips if t.verification_status == "rejected"),
            "contribution_points": sum(c.points_awarded for c in contribs),
        },
    }


@router.patch("/profile/consent")
async def update_profile_consent(
    payload: ConsentUpdateRequest,
    user: CommunityUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    if payload.preferred_language is not None:
        user.preferred_language = payload.preferred_language
    if payload.home_district is not None:
        user.home_district = payload.home_district
    if payload.consent_data_collection is not None:
        user.consent_data_collection = payload.consent_data_collection
        if not payload.consent_data_collection:
            user.consent_ml_training = False
    if payload.consent_ml_training is not None:
        if payload.consent_ml_training and not user.consent_data_collection:
            raise HTTPException(status_code=400, detail="Data collection consent is required before ML training consent.")
        user.consent_ml_training = payload.consent_ml_training
    user.consent_updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(user)
    return {"user": _user_dict(user)}


@router.delete("/account")
async def delete_account_and_data(
    request: Request,
    user: CommunityUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """
    Erase personal identifiers, scrub exact GPS coordinates, unlink uploaded photos from disk,
    revoke active tokens, and exclude all contributor trips from maps and ML training.
    """
    enforce_rate_limit(request, user_id=user.id)
    media_root = Path(settings.COMMUNITY_MEDIA_DIR)
    trips_res = await db.execute(
        select(FishingTrip).options(selectinload(FishingTrip.media_items)).where(FishingTrip.contributor_id == user.id)
    )
    for t in trips_res.scalars().all():
        for m in list(t.media_items or []):
            try:
                fpath = safe_resolve_media_path(m.storage_path, media_root)
                if fpath.is_file():
                    fpath.unlink()
            except Exception:
                pass
            await db.delete(m)
        _, c_lat, c_lon = snap_to_grid_cell(t.fishing_latitude, t.fishing_longitude)
        t.fishing_latitude = c_lat
        t.fishing_longitude = c_lon
        t.fishing_location = f"SRID=4326;POINT({c_lon} {c_lat})"
        t.departure_location = "Deleted Account"
        t.return_location = None
        t.is_deleted = True
    user.username = f"deleted_{user.id[:8]}"
    user.display_name = "Deleted Contributor"
    user.home_district = None
    user.token_version = int(user.token_version) + 1
    user.is_active = False
    user.consent_data_collection = False
    user.consent_ml_training = False
    user.consent_updated_at = datetime.now(timezone.utc)
    await db.commit()
    return {"status": "deleted", "user_id": user.id}


@router.post("/trips", status_code=status.HTTP_201_CREATED)
async def submit_trip(
    payload: TripSubmitRequest,
    request: Request,
    user: CommunityUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    enforce_rate_limit(request)
    if not user.consent_data_collection:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Active data collection consent is required before submitting trips.",
        )

    # Idempotent lookup on client_submission_id for safe offline retry
    dup_res = await db.execute(
        select(FishingTrip).where(FishingTrip.client_submission_id == payload.client_submission_id)
    )
    dup_existing = dup_res.scalar_one_or_none()
    if dup_existing is not None:
        if dup_existing.contributor_id != user.id:
            raise HTTPException(status_code=409, detail="Conflicting client_submission_id")
        loaded = await _load_trip(db, dup_existing.id)
        return {"trip": _trip_to_dict(loaded, include_coordinates=True), "deduplicated": True}

    recent_res = await db.execute(
        select(FishingTrip).where(FishingTrip.is_deleted.is_(False))
    )
    existing_dicts = [
        {
            "id": t.id,
            "client_submission_id": t.client_submission_id,
            "contributor_id": t.contributor_id,
            "trip_date": t.trip_date,
            "fishing_latitude": t.fishing_latitude,
            "fishing_longitude": t.fishing_longitude,
            "verification_status": t.verification_status,
            "is_deleted": t.is_deleted,
        }
        for t in recent_res.scalars().all()
    ]

    val = validate_trip_submission(payload.model_dump(), existing_trips=existing_dicts, contributor_id=user.id)
    if not val["valid"]:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"errors": val["hard_errors"]})

    xval = cross_validate_trip(
        {
            "fishing_latitude": payload.fishing_latitude,
            "fishing_longitude": payload.fishing_longitude,
            "grid_cell_id": val["grid_cell_id"],
        },
        nearby_trips=existing_dicts,
    )
    quality = compute_data_quality_score(payload.model_dump(), val, xval, contributor_reliability=user.reliability_score)

    trip = FishingTrip(
        id=str(uuid.uuid4()),
        client_submission_id=payload.client_submission_id,
        contributor_id=user.id,
        trip_date=payload.trip_date,
        departure_location=payload.departure_location.strip(),
        departure_geom=(
            f"SRID=4326;POINT({payload.departure_longitude} {payload.departure_latitude})"
            if payload.departure_latitude is not None and payload.departure_longitude is not None
            else None
        ),
        fishing_latitude=payload.fishing_latitude,
        fishing_longitude=payload.fishing_longitude,
        fishing_location=f"SRID=4326;POINT({payload.fishing_longitude} {payload.fishing_latitude})",
        grid_cell_id=val["grid_cell_id"],
        gps_source=payload.gps_source,
        gps_accuracy_m=payload.gps_accuracy_m,
        return_location=payload.return_location,
        departure_time=payload.departure_time,
        return_time=payload.return_time,
        fishing_duration_hours=payload.fishing_duration_hours,
        fishing_method=payload.fishing_method.lower(),
        boat_category=payload.boat_category.lower(),
        is_zero_catch=payload.is_zero_catch,
        total_catch_kg=val["total_catch_kg"],
        cpue_kg_per_hour=val["cpue_kg_per_hour"],
        verification_status=val["recommended_status"],
        quality_score=quality["quality_score"],
        quality_flags_json=json.dumps(val["soft_flags"]),
        cross_validation_json=json.dumps(xval),
        auto_env_context_json=json.dumps(payload.auto_env_context or {}),
        reported_at=datetime.now(timezone.utc),
    )
    db.add(trip)

    if not payload.is_zero_catch:
        for item in payload.catches:
            sp = SPECIES_BY_ID[item.species_id]
            db.add(
                FishingCatch(
                    trip_id=trip.id,
                    species_id=item.species_id,
                    species_english=sp["english_name"],
                    species_marathi=sp["marathi_name"],
                    quantity_kg=item.quantity_kg,
                    notes=item.notes,
                )
            )

    if payload.observation:
        db.add(
            TripObservation(
                trip_id=trip.id,
                sea_condition=payload.observation.sea_condition,
                water_appearance=payload.observation.water_appearance,
                weather_condition=payload.observation.weather_condition,
                wind_condition=payload.observation.wind_condition,
                unusual_observations=payload.observation.unusual_observations,
                notes=payload.observation.notes,
            )
        )

    await db.commit()
    loaded = await _load_trip(db, trip.id)
    return {"trip": _trip_to_dict(loaded, include_coordinates=True), "deduplicated": False}


@router.get("/trips/me")
async def list_my_trips(
    user: CommunityUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    stmt = (
        select(FishingTrip)
        .options(
            selectinload(FishingTrip.catches),
            selectinload(FishingTrip.observation),
            selectinload(FishingTrip.media_items),
        )
        .where(FishingTrip.contributor_id == user.id, FishingTrip.is_deleted.is_(False))
        .order_by(desc(FishingTrip.created_at))
    )
    res = await db.execute(stmt)
    trips = res.scalars().all()
    return {"trips": [_trip_to_dict(t, include_coordinates=True) for t in trips]}


@router.get("/trips/{trip_id}")
async def get_trip_detail(
    trip_id: str,
    request: Request,
    user: CommunityUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    enforce_rate_limit(request, user_id=user.id)
    trip = await _load_trip(db, trip_id)
    if trip is None:
        raise HTTPException(status_code=404, detail="Trip not found")
    if trip.contributor_id != user.id and user.role != "admin":
        raise HTTPException(status_code=403, detail="Access denied to private fishing trip details")
    return {"trip": _trip_to_dict(trip, include_coordinates=True)}


@router.put("/trips/{trip_id}")
async def update_pending_trip(
    trip_id: str,
    payload: TripSubmitRequest,
    request: Request,
    user: CommunityUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    enforce_rate_limit(request, user_id=user.id)
    trip = await _load_trip(db, trip_id)
    if trip is None:
        raise HTTPException(status_code=404, detail="Trip not found")
    if trip.contributor_id != user.id and user.role != "admin":
        raise HTTPException(status_code=403, detail="Only the trip owner or an administrator may edit this trip")
    if trip.verification_status == "verified":
        raise HTTPException(status_code=409, detail="Verified trips are immutable and cannot be modified")
    if payload.expected_version is not None and payload.expected_version != trip.version:
        raise HTTPException(
            status_code=409,
            detail=f"Trip version conflict (expected {payload.expected_version}, current {trip.version}). Refresh and retry.",
        )

    # Preserve pre-edit snapshot in audit log
    prev_snapshot = _trip_to_dict(trip, include_coordinates=True)
    val = validate_trip_submission(payload.model_dump(), existing_trips=[], contributor_id=trip.contributor_id)
    if not val["valid"]:
        raise HTTPException(status_code=422, detail={"errors": val["hard_errors"]})

    xval = cross_validate_trip(
        {
            "fishing_latitude": payload.fishing_latitude,
            "fishing_longitude": payload.fishing_longitude,
            "grid_cell_id": val["grid_cell_id"],
        }
    )
    quality = compute_data_quality_score(payload.model_dump(), val, xval, contributor_reliability=user.reliability_score)
    prev_status = trip.verification_status

    trip.trip_date = payload.trip_date
    trip.departure_location = payload.departure_location.strip()
    trip.fishing_latitude = payload.fishing_latitude
    trip.fishing_longitude = payload.fishing_longitude
    trip.fishing_location = f"SRID=4326;POINT({payload.fishing_longitude} {payload.fishing_latitude})"
    trip.grid_cell_id = val["grid_cell_id"]
    trip.gps_source = payload.gps_source
    trip.gps_accuracy_m = payload.gps_accuracy_m
    trip.return_location = payload.return_location
    trip.departure_time = payload.departure_time
    trip.return_time = payload.return_time
    trip.fishing_duration_hours = payload.fishing_duration_hours
    trip.fishing_method = payload.fishing_method.lower()
    trip.boat_category = payload.boat_category.lower()
    trip.is_zero_catch = payload.is_zero_catch
    trip.total_catch_kg = val["total_catch_kg"]
    trip.cpue_kg_per_hour = val["cpue_kg_per_hour"]
    trip.verification_status = val["recommended_status"]
    trip.quality_score = quality["quality_score"]
    trip.quality_flags_json = json.dumps(val["soft_flags"])
    trip.cross_validation_json = json.dumps(xval)
    trip.version = int(trip.version) + 1

    trip.catches.clear()
    if not payload.is_zero_catch:
        for item in payload.catches:
            sp = SPECIES_BY_ID[item.species_id]
            trip.catches.append(
                FishingCatch(
                    trip_id=trip.id,
                    species_id=item.species_id,
                    species_english=sp["english_name"],
                    species_marathi=sp["marathi_name"],
                    quantity_kg=item.quantity_kg,
                    notes=item.notes,
                )
            )

    if payload.observation:
        if trip.observation is None:
            trip.observation = TripObservation(trip_id=trip.id)
        trip.observation.sea_condition = payload.observation.sea_condition
        trip.observation.water_appearance = payload.observation.water_appearance
        trip.observation.weather_condition = payload.observation.weather_condition
        trip.observation.wind_condition = payload.observation.wind_condition
        trip.observation.unusual_observations = payload.observation.unusual_observations
        trip.observation.notes = payload.observation.notes

    db.add(
        DataVerificationLog(
            trip_id=trip.id,
            reviewer_id=user.id,
            previous_status=prev_status,
            new_status=trip.verification_status,
            verification_notes="Contributor edited submission before verification",
            snapshot_json=json.dumps(prev_snapshot),
        )
    )
    await db.commit()
    loaded = await _load_trip(db, trip.id)
    return {"trip": _trip_to_dict(loaded, include_coordinates=True)}


@router.post("/trips/{trip_id}/media", status_code=status.HTTP_201_CREATED)
async def upload_trip_media(
    trip_id: str,
    request: Request,
    file: UploadFile = File(...),
    user: CommunityUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    enforce_rate_limit(request, auth_endpoint=True, user_id=user.id)
    trip = await _load_trip(db, trip_id)
    if trip is None:
        raise HTTPException(status_code=404, detail="Trip not found")
    if trip.contributor_id != user.id and user.role != "admin":
        raise HTTPException(status_code=403, detail="Access denied")

    raw_bytes = await file.read(MAX_MEDIA_BYTES + 1)
    if len(raw_bytes) > MAX_MEDIA_BYTES:
        raise HTTPException(status_code=413, detail="Image exceeds 5 MB limit")

    mime = _detect_image_mime(raw_bytes)
    if mime not in ALLOWED_MIME_EXT:
        raise HTTPException(status_code=415, detail="Only JPEG, PNG, or WEBP images are accepted")

    clean_bytes = strip_jpeg_exif(raw_bytes) if mime == "image/jpeg" else raw_bytes
    digest = hashlib.sha256(clean_bytes).hexdigest()

    existing_media = next((m for m in (trip.media_items or []) if m.sha256_hash == digest), None)
    if existing_media is not None:
        return {
            "media": {
                "id": existing_media.id,
                "media_type": existing_media.media_type,
                "file_size_bytes": existing_media.file_size_bytes,
                "url": f"/api/v1/community/media/{existing_media.id}",
            },
            "deduplicated": True,
        }

    media_id = str(uuid.uuid4())
    ext = ALLOWED_MIME_EXT[mime]
    media_dir = Path(settings.COMMUNITY_MEDIA_DIR)
    media_dir.mkdir(parents=True, exist_ok=True)
    file_path = safe_resolve_media_path(str(media_dir / f"{media_id}{ext}"), media_dir)
    file_path.write_bytes(clean_bytes)

    media = TripMedia(
        id=media_id,
        trip_id=trip.id,
        storage_path=str(file_path),
        media_type=mime,
        file_size_bytes=len(clean_bytes),
        sha256_hash=digest,
    )
    db.add(media)
    await db.commit()
    return {
        "media": {
            "id": media.id,
            "media_type": media.media_type,
            "file_size_bytes": media.file_size_bytes,
            "url": f"/api/v1/community/media/{media.id}",
        },
        "deduplicated": False,
    }


@router.get("/media/{media_id}")
async def get_trip_media(
    media_id: str,
    request: Request,
    user: CommunityUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_rate_limit(request, user_id=user.id)
    res = await db.execute(select(TripMedia).where(TripMedia.id == media_id))
    media = res.scalar_one_or_none()
    if media is None:
        raise HTTPException(status_code=404, detail="Media not found")

    trip = await _load_trip(db, media.trip_id)
    if trip is None or (trip.contributor_id != user.id and user.role != "admin"):
        raise HTTPException(status_code=403, detail="Access denied to private trip photograph")

    media_dir = Path(settings.COMMUNITY_MEDIA_DIR)
    try:
        fpath = safe_resolve_media_path(media.storage_path, media_dir)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail="Invalid media storage path") from exc
    if not fpath.is_file():
        raise HTTPException(status_code=404, detail="Media file missing on disk")
    return FileResponse(
        fpath,
        media_type=media.media_type,
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.get("/contributions")
async def get_my_contributions(
    user: CommunityUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    res = await db.execute(
        select(ContributionHistory)
        .where(ContributionHistory.contributor_id == user.id)
        .order_by(desc(ContributionHistory.created_at))
    )
    items = res.scalars().all()
    return {
        "total_points": sum(i.points_awarded for i in items),
        "history": [
            {
                "id": i.id,
                "trip_id": i.trip_id,
                "points_awarded": i.points_awarded,
                "reason_code": i.reason_code,
                "reason": i.reason,
                "created_at": i.created_at.isoformat(),
            }
            for i in items
        ],
    }


@router.get("/map/aggregated")
async def get_aggregated_community_map(
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """
    Privacy-aware public map layer returning ONLY 0.25-deg grid cells with sufficient
    verified reports (`>= COMMUNITY_MIN_AGGREGATE_REPORTS` and `>= COMMUNITY_MIN_AGGREGATE_CONTRIBUTORS`).
    Never exposes individual trip coordinates or contributor IDs.
    """
    res = await db.execute(
        select(FishingTrip)
        .options(selectinload(FishingTrip.catches))
        .where(FishingTrip.verification_status == "verified", FishingTrip.is_deleted.is_(False))
    )
    trips = [
        {
            "id": t.id,
            "contributor_id": t.contributor_id,
            "trip_date": t.trip_date.isoformat(),
            "reported_at": t.reported_at.isoformat() if t.reported_at else None,
            "fishing_latitude": t.fishing_latitude,
            "fishing_longitude": t.fishing_longitude,
            "grid_cell_id": t.grid_cell_id,
            "is_zero_catch": t.is_zero_catch,
            "cpue_kg_per_hour": t.cpue_kg_per_hour,
            "verification_status": t.verification_status,
            "is_deleted": t.is_deleted,
            "catches": [{"species_english": c.species_english} for c in (t.catches or [])],
        }
        for t in res.scalars().all()
    ]
    return aggregate_community_map_cells(
        trips,
        min_reports=settings.COMMUNITY_MIN_AGGREGATE_REPORTS,
        min_contributors=settings.COMMUNITY_MIN_AGGREGATE_CONTRIBUTORS,
        delay_hours=settings.COMMUNITY_PUBLIC_DELAY_HOURS,
    )
