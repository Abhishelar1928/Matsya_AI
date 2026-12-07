"""
MatsyaAI Maharashtra — Administrator Community Verification & Coverage Dashboard APIs.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.core.database import get_db
from backend.app.models.community import (
    CommunityUser,
    ContributionHistory,
    DataVerificationLog,
    FishingTrip,
)
from backend.app.schemas.community import VerifyTripRequest
from backend.app.services.community.auth_deps import require_admin
from backend.app.services.community.validation import (
    compute_bias_and_coverage_metrics,
    compute_trip_points,
)
from backend.app.api.v1.community import _load_trip, _trip_to_dict

router = APIRouter(prefix="/admin/community", tags=["Admin Community Verification"])


@router.get("/pending")
async def list_admin_queue(
    status_filter: Optional[str] = Query(None, alias="status"),
    admin: CommunityUser = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    stmt = (
        select(FishingTrip)
        .options(
            selectinload(FishingTrip.catches),
            selectinload(FishingTrip.observation),
            selectinload(FishingTrip.media_items),
            selectinload(FishingTrip.contributor),
        )
        .where(FishingTrip.is_deleted.is_(False))
        .order_by(desc(FishingTrip.created_at))
    )
    if status_filter:
        stmt = stmt.where(FishingTrip.verification_status == status_filter)
    else:
        stmt = stmt.where(FishingTrip.verification_status.in_(("pending", "flagged")))

    res = await db.execute(stmt)
    trips = res.scalars().all()
    items = []
    for t in trips:
        d = _trip_to_dict(t, include_coordinates=True)
        d["contributor"] = (
            {
                "id": t.contributor.id,
                "display_name": t.contributor.display_name,
                "home_district": t.contributor.home_district,
                "reliability_score": t.contributor.reliability_score,
                "consent_ml_training": t.contributor.consent_ml_training,
            }
            if t.contributor
            else None
        )
        items.append(d)
    return {"count": len(items), "trips": items}


@router.get("/trips/{trip_id}")
async def inspect_trip_admin(
    trip_id: str,
    admin: CommunityUser = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    trip = await _load_trip(db, trip_id)
    if trip is None:
        raise HTTPException(status_code=404, detail="Trip not found")

    contrib_res = await db.execute(select(CommunityUser).where(CommunityUser.id == trip.contributor_id))
    contrib = contrib_res.scalar_one_or_none()
    logs_res = await db.execute(
        select(DataVerificationLog)
        .where(DataVerificationLog.trip_id == trip.id)
        .order_by(desc(DataVerificationLog.created_at))
    )
    data = _trip_to_dict(trip, include_coordinates=True)
    data["contributor"] = (
        {
            "id": contrib.id,
            "display_name": contrib.display_name,
            "home_district": contrib.home_district,
            "reliability_score": contrib.reliability_score,
            "consent_ml_training": contrib.consent_ml_training,
        }
        if contrib
        else None
    )
    data["verification_logs"] = [
        {
            "id": l.id,
            "reviewer_id": l.reviewer_id,
            "previous_status": l.previous_status,
            "new_status": l.new_status,
            "verification_notes": l.verification_notes,
            "created_at": l.created_at.isoformat(),
        }
        for l in logs_res.scalars().all()
    ]
    return {"trip": data}


@router.patch("/trips/{trip_id}/verify")
async def verify_trip_admin(
    trip_id: str,
    payload: VerifyTripRequest,
    admin: CommunityUser = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    trip = await _load_trip(db, trip_id)
    if trip is None:
        raise HTTPException(status_code=404, detail="Trip not found")
    if payload.expected_version is not None and payload.expected_version != trip.version:
        raise HTTPException(
            status_code=409,
            detail=f"Trip version conflict (expected {payload.expected_version}, current {trip.version}). Refresh and retry.",
        )

    prev_status = trip.verification_status
    snapshot = _trip_to_dict(trip, include_coordinates=True)
    trip.verification_status = payload.new_status
    trip.version = int(trip.version) + 1

    db.add(
        DataVerificationLog(
            trip_id=trip.id,
            reviewer_id=admin.id,
            previous_status=prev_status,
            new_status=payload.new_status,
            verification_notes=payload.verification_notes,
            snapshot_json=json.dumps(snapshot),
        )
    )

    contrib_res = await db.execute(select(CommunityUser).where(CommunityUser.id == trip.contributor_id))
    contrib = contrib_res.scalar_one_or_none()

    points_awarded_now = 0
    if payload.new_status == "verified" and contrib is not None:
        all_user_trips = await db.execute(
            select(FishingTrip).where(
                FishingTrip.contributor_id == contrib.id,
                FishingTrip.is_deleted.is_(False),
            )
        )
        u_trips = all_user_trips.scalars().all()
        ver_cnt = sum(1 for t in u_trips if t.verification_status == "verified")
        rej_cnt = sum(1 for t in u_trips if t.verification_status == "rejected")
        contrib.reliability_score = round((ver_cnt + 2.0) / (ver_cnt + rej_cnt + 4.0), 4)

        has_photo = len(trip.media_items or []) > 0
        existing_reasons_res = await db.execute(
            select(ContributionHistory.reason_code).where(
                ContributionHistory.contributor_id == contrib.id,
                ContributionHistory.trip_id == trip.id,
            )
        )
        existing_reasons = {r for r in existing_reasons_res.scalars().all()}
        awards = compute_trip_points(
            {
                "is_zero_catch": trip.is_zero_catch,
                "catches": [{"species_id": c.species_id} for c in (trip.catches or [])],
                "gps_source": trip.gps_source,
            },
            verified_trip_count=ver_cnt,
            has_photo=has_photo,
        )
        for aw in awards:
            if aw["reason_code"] in existing_reasons:
                continue
            db.add(
                ContributionHistory(
                    contributor_id=contrib.id,
                    trip_id=trip.id,
                    points_awarded=aw["points_awarded"],
                    reason_code=aw["reason_code"],
                    reason=aw["reason"],
                )
            )
            points_awarded_now += aw["points_awarded"]
    elif payload.new_status == "rejected" and contrib is not None:
        all_user_trips = await db.execute(
            select(FishingTrip).where(
                FishingTrip.contributor_id == contrib.id,
                FishingTrip.is_deleted.is_(False),
            )
        )
        u_trips = all_user_trips.scalars().all()
        ver_cnt = sum(1 for t in u_trips if t.verification_status == "verified")
        rej_cnt = sum(1 for t in u_trips if t.verification_status == "rejected")
        contrib.reliability_score = round((ver_cnt + 2.0) / (ver_cnt + rej_cnt + 4.0), 4)

    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Duplicate verification point allocation detected")

    loaded = await _load_trip(db, trip.id)
    return {
        "trip": _trip_to_dict(loaded, include_coordinates=True),
        "points_awarded": points_awarded_now,
    }


@router.get("/dataset/stats")
async def get_community_dataset_stats(
    admin: CommunityUser = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    res = await db.execute(
        select(FishingTrip).where(FishingTrip.is_deleted.is_(False))
    )
    trips = [
        {
            "id": t.id,
            "contributor_id": t.contributor_id,
            "trip_date": t.trip_date.isoformat(),
            "fishing_latitude": t.fishing_latitude,
            "fishing_longitude": t.fishing_longitude,
            "grid_cell_id": t.grid_cell_id,
            "fishing_method": t.fishing_method,
            "boat_category": t.boat_category,
            "is_zero_catch": t.is_zero_catch,
            "verification_status": t.verification_status,
            "is_deleted": t.is_deleted,
        }
        for t in res.scalars().all()
    ]
    return compute_bias_and_coverage_metrics(trips)


@router.post("/dataset/export")
async def export_verified_dataset(
    admin: CommunityUser = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """
    Export strictly `verified` trips from contributors with active `consent_ml_training = True`
    for isolated experimental ML dataset preparation. Never modifies raw trips.
    """
    stmt = (
        select(FishingTrip)
        .join(CommunityUser, FishingTrip.contributor_id == CommunityUser.id)
        .options(
            selectinload(FishingTrip.catches),
            selectinload(FishingTrip.observation),
            selectinload(FishingTrip.media_items),
        )
        .where(
            FishingTrip.is_deleted.is_(False),
            FishingTrip.verification_status == "verified",
            CommunityUser.consent_ml_training.is_(True),
        )
    )
    res = await db.execute(stmt)
    trips = res.scalars().all()
    records = [_trip_to_dict(t, include_coordinates=True) for t in trips]
    stats = compute_bias_and_coverage_metrics(records)
    return {
        "export_version": f"community_export_{len(records)}",
        "verified_ml_consented_count": len(records),
        "dataset_summary": stats,
        "records": records,
    }
