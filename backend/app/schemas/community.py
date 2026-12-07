"""
MatsyaAI Maharashtra — Pydantic schemas for Community Intelligence Network APIs.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(..., min_length=6, max_length=128)
    display_name: str = Field(..., min_length=2, max_length=120)
    home_district: Optional[str] = Field(None, max_length=64)
    preferred_language: Literal["en", "mr"] = "en"
    consent_data_collection: bool = False
    consent_ml_training: bool = False
    admin_bootstrap_key: Optional[str] = None


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)


class ConsentUpdateRequest(BaseModel):
    preferred_language: Optional[Literal["en", "mr"]] = None
    home_district: Optional[str] = Field(None, max_length=64)
    consent_data_collection: Optional[bool] = None
    consent_ml_training: Optional[bool] = None


class CatchItemIn(BaseModel):
    species_id: str = Field(..., min_length=1, max_length=64)
    quantity_kg: float = Field(..., ge=0.0, le=50000.0)
    notes: Optional[str] = Field(None, max_length=500)


class ObservationIn(BaseModel):
    sea_condition: Optional[str] = Field(None, max_length=64)
    water_appearance: Optional[str] = Field(None, max_length=64)
    weather_condition: Optional[str] = Field(None, max_length=64)
    wind_condition: Optional[str] = Field(None, max_length=64)
    unusual_observations: Optional[str] = Field(None, max_length=500)
    notes: Optional[str] = Field(None, max_length=1000)


class TripSubmitRequest(BaseModel):
    client_submission_id: str = Field(..., min_length=8, max_length=64)
    trip_date: date
    departure_location: str = Field(..., min_length=2, max_length=160)
    departure_latitude: Optional[float] = Field(None, ge=-90.0, le=90.0)
    departure_longitude: Optional[float] = Field(None, ge=-180.0, le=180.0)
    fishing_latitude: float = Field(..., ge=-90.0, le=90.0)
    fishing_longitude: float = Field(..., ge=-180.0, le=180.0)
    gps_source: Literal["gps", "map_manual"] = "map_manual"
    gps_accuracy_m: Optional[float] = Field(None, ge=0.0, le=100000.0)
    return_location: Optional[str] = Field(None, max_length=160)
    departure_time: Optional[datetime] = None
    return_time: Optional[datetime] = None
    fishing_duration_hours: float = Field(..., gt=0.0, le=168.0)
    fishing_method: str = Field(..., min_length=2, max_length=64)
    boat_category: str = Field(..., min_length=2, max_length=64)
    is_zero_catch: bool = False
    catches: List[CatchItemIn] = Field(default_factory=list)
    observation: Optional[ObservationIn] = None
    expected_version: Optional[int] = Field(None, ge=1)
    auto_env_context: Optional[Dict[str, Any]] = None


class VerifyTripRequest(BaseModel):
    new_status: Literal["pending", "verified", "rejected", "flagged"]
    verification_notes: Optional[str] = Field(None, max_length=1000)
    expected_version: Optional[int] = Field(None, ge=1)
