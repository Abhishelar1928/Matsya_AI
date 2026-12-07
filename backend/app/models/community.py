"""
MatsyaAI Maharashtra — Community Intelligence Network ORM models.

Stores fisherman-contributed trips, multi-species catches, zero-catch reports,
optional sea/weather observations, private media uploads, non-quantity-based
contribution points, and immutable verification audit logs.

Privacy & ML Safety:
- Exact coordinates (`fishing_location`, `fishing_latitude`, `fishing_longitude`)
  are private to the contributing fisherman and authorized admins.
- Only `verified` trips with `consent_ml_training = True` are eligible for
  isolated experimental ML datasets.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
import uuid

from geoalchemy2 import Geometry
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> str:
    return str(uuid.uuid4())


class CommunityUser(Base):
    __tablename__ = "community_users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="fisherman")
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    home_district: Mapped[str | None] = mapped_column(String(64), nullable=True)
    preferred_language: Mapped[str] = mapped_column(String(8), nullable=False, default="en")
    consent_data_collection: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    consent_ml_training: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    consent_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reliability_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    token_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)

    __table_args__ = (
        CheckConstraint("role IN ('fisherman', 'admin')", name="ck_community_users_role"),
        CheckConstraint("preferred_language IN ('en', 'mr')", name="ck_community_users_lang"),
        CheckConstraint("reliability_score >= 0.0 AND reliability_score <= 1.0", name="ck_community_users_reliability"),
    )

    trips: Mapped[list["FishingTrip"]] = relationship(
        back_populates="contributor", cascade="all, delete-orphan", foreign_keys="FishingTrip.contributor_id"
    )
    contributions: Mapped[list["ContributionHistory"]] = relationship(
        back_populates="contributor", cascade="all, delete-orphan"
    )


class FishSpecies(Base):
    __tablename__ = "fish_species"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    scientific_name: Mapped[str] = mapped_column(String(160), nullable=False)
    english_name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    marathi_name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(32), nullable=False, default="other")
    plausible_max_kg_per_trip: Mapped[float] = mapped_column(Float, nullable=False, default=5000.0)


class FishingTrip(Base):
    __tablename__ = "fishing_trips"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    client_submission_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    contributor_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("community_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    trip_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    departure_location: Mapped[str] = mapped_column(String(160), nullable=False)
    departure_geom: Mapped[str | None] = mapped_column(Geometry("POINT", srid=4326), nullable=True)
    fishing_latitude: Mapped[float] = mapped_column(Float, nullable=False)
    fishing_longitude: Mapped[float] = mapped_column(Float, nullable=False)
    fishing_location: Mapped[str] = mapped_column(Geometry("POINT", srid=4326), nullable=False)
    grid_cell_id: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    gps_source: Mapped[str] = mapped_column(String(24), nullable=False, default="map_manual")
    gps_accuracy_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    return_location: Mapped[str | None] = mapped_column(String(160), nullable=True)
    departure_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    return_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    fishing_duration_hours: Mapped[float] = mapped_column(Float, nullable=False)
    fishing_method: Mapped[str] = mapped_column(String(64), nullable=False)
    boat_category: Mapped[str] = mapped_column(String(64), nullable=False)
    is_zero_catch: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    total_catch_kg: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    cpue_kg_per_hour: Mapped[float | None] = mapped_column(Float, nullable=True)
    verification_status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending", index=True)
    quality_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    quality_flags_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    cross_validation_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    auto_env_context_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    reported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)

    __table_args__ = (
        CheckConstraint("fishing_duration_hours > 0.0 AND fishing_duration_hours <= 168.0", name="ck_fishing_trips_duration"),
        CheckConstraint("total_catch_kg >= 0.0", name="ck_fishing_trips_catch_kg"),
        CheckConstraint(
            "verification_status IN ('pending', 'verified', 'rejected', 'flagged')",
            name="ck_fishing_trips_status",
        ),
        CheckConstraint("gps_source IN ('gps', 'map_manual')", name="ck_fishing_trips_gps_source"),
        Index("ix_fishing_trips_status_date", "verification_status", "trip_date"),
        Index("ix_fishing_trips_grid_status", "grid_cell_id", "verification_status"),
    )

    contributor: Mapped["CommunityUser"] = relationship(back_populates="trips", foreign_keys=[contributor_id])
    catches: Mapped[list["FishingCatch"]] = relationship(back_populates="trip", cascade="all, delete-orphan")
    observation: Mapped["TripObservation | None"] = relationship(
        back_populates="trip", uselist=False, cascade="all, delete-orphan"
    )
    media_items: Mapped[list["TripMedia"]] = relationship(back_populates="trip", cascade="all, delete-orphan")
    verification_logs: Mapped[list["DataVerificationLog"]] = relationship(
        back_populates="trip", cascade="all, delete-orphan"
    )


class FishingCatch(Base):
    __tablename__ = "fishing_catches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    trip_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("fishing_trips.id", ondelete="CASCADE"), nullable=False, index=True
    )
    species_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("fish_species.id"), nullable=False, index=True
    )
    species_english: Mapped[str] = mapped_column(String(120), nullable=False)
    species_marathi: Mapped[str] = mapped_column(String(120), nullable=False)
    quantity_kg: Mapped[float] = mapped_column(Float, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (CheckConstraint("quantity_kg >= 0.0", name="ck_fishing_catches_qty"),)

    trip: Mapped["FishingTrip"] = relationship(back_populates="catches")


class TripObservation(Base):
    __tablename__ = "trip_observations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    trip_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("fishing_trips.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    sea_condition: Mapped[str | None] = mapped_column(String(64), nullable=True)
    water_appearance: Mapped[str | None] = mapped_column(String(64), nullable=True)
    weather_condition: Mapped[str | None] = mapped_column(String(64), nullable=True)
    wind_condition: Mapped[str | None] = mapped_column(String(64), nullable=True)
    unusual_observations: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    trip: Mapped["FishingTrip"] = relationship(back_populates="observation")


class TripMedia(Base):
    __tablename__ = "trip_media"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    trip_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("fishing_trips.id", ondelete="CASCADE"), nullable=False, index=True
    )
    storage_path: Mapped[str] = mapped_column(String(255), nullable=False)
    media_type: Mapped[str] = mapped_column(String(64), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    __table_args__ = (
        UniqueConstraint("trip_id", "sha256_hash", name="uq_trip_media_trip_sha256"),
    )

    trip: Mapped["FishingTrip"] = relationship(back_populates="media_items")


class ContributionHistory(Base):
    __tablename__ = "contribution_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    contributor_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("community_users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    trip_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("fishing_trips.id", ondelete="SET NULL"), nullable=True, index=True
    )
    points_awarded: Mapped[int] = mapped_column(Integer, nullable=False)
    reason_code: Mapped[str] = mapped_column(String(48), nullable=False)
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    __table_args__ = (
        CheckConstraint("points_awarded >= 0", name="ck_contribution_history_points"),
        UniqueConstraint("contributor_id", "trip_id", "reason_code", name="uq_contrib_trip_reason"),
    )

    contributor: Mapped["CommunityUser"] = relationship(back_populates="contributions")


class DataVerificationLog(Base):
    __tablename__ = "data_verification_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    trip_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("fishing_trips.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reviewer_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("community_users.id"), nullable=False, index=True
    )
    previous_status: Mapped[str] = mapped_column(String(20), nullable=False)
    new_status: Mapped[str] = mapped_column(String(20), nullable=False)
    verification_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    snapshot_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    trip: Mapped["FishingTrip"] = relationship(back_populates="verification_logs")
