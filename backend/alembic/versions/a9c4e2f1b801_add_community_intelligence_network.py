"""add community intelligence network tables

Revision ID: a9c4e2f1b801
Revises: f8b2d1c3e4a5
Create Date: 2026-12-05 01:40:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import geoalchemy2

revision: str = "a9c4e2f1b801"
down_revision: Union[str, None] = "f8b2d1c3e4a5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


SEED_SPECIES = [
    ("pomfret_silver", "Pampus argenteus", "Silver Pomfret", "पापलेट (सफेद)", "pelagic", 1500.0),
    ("pomfret_black", "Parastromateus niger", "Black Pomfret", "हलवा", "pelagic", 1500.0),
    ("bombay_duck", "Harpadon nehereus", "Bombay Duck", "बोंबील", "pelagic", 2500.0),
    ("mackerel", "Rastrelliger kanagurta", "Indian Mackerel", "बांगडा", "pelagic", 3000.0),
    ("sardine", "Sardinella longiceps", "Oil Sardine", "तारली", "pelagic", 4000.0),
    ("prawn", "Penaeus / Metapenaeus spp.", "Prawn / Shrimp", "कोळंबी", "crustacean", 1200.0),
    ("surmai", "Scomberomorus commerson", "Kingfish / Surmai", "सुरमई", "pelagic", 1500.0),
    ("rawas", "Eleutheronema tetradactylum", "Indian Salmon (Rawas)", "रावस", "demersal", 800.0),
    ("ghol", "Protonibea diacanthus", "Blackspotted Croaker (Ghol)", "घोळ", "demersal", 800.0),
    ("koth", "Otolithoides biauritus", "Croaker (Koth / Dhoma)", "ढोमा / कोथ", "demersal", 1500.0),
    ("squid", "Uroteuthis duvaucelii", "Squid", "माकूळ", "cephalopod", 1500.0),
    ("cuttlefish", "Sepia pharaonis", "Cuttlefish", "गोट्या माकूळ", "cephalopod", 1200.0),
    ("tuna", "Thunnus / Katsuwonus spp.", "Yellowfin / Skipjack Tuna", "कुपा", "pelagic", 3000.0),
    ("ribbonfish", "Trichiurus lepturus", "Ribbonfish", "वागटी / बाला", "demersal", 3000.0),
    ("lobster", "Panulirus polyphagus", "Spiny Lobster", "शेवंड", "crustacean", 400.0),
    ("other", "Unclassified", "Other / Mixed Catch", "इतर", "other", 5000.0),
]


def _point(nullable: bool) -> sa.Column:
    return geoalchemy2.types.Geometry(
        geometry_type="POINT",
        srid=4326,
        from_text="ST_GeomFromEWKT",
        name="geometry",
    )


def upgrade() -> None:
    op.create_table(
        "community_users",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("username", sa.String(64), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(20), nullable=False, server_default="fisherman"),
        sa.Column("display_name", sa.String(120), nullable=False),
        sa.Column("home_district", sa.String(64), nullable=True),
        sa.Column("preferred_language", sa.String(8), nullable=False, server_default="en"),
        sa.Column("consent_data_collection", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("consent_ml_training", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("consent_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reliability_score", sa.Float(), nullable=False, server_default="0.5"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("role IN ('fisherman', 'admin')", name="ck_community_users_role"),
        sa.CheckConstraint("preferred_language IN ('en', 'mr')", name="ck_community_users_lang"),
        sa.CheckConstraint("reliability_score >= 0.0 AND reliability_score <= 1.0", name="ck_community_users_reliability"),
    )
    op.create_index("ix_community_users_username", "community_users", ["username"])

    fish_species_table = op.create_table(
        "fish_species",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("scientific_name", sa.String(160), nullable=False),
        sa.Column("english_name", sa.String(120), nullable=False),
        sa.Column("marathi_name", sa.String(120), nullable=False),
        sa.Column("category", sa.String(32), nullable=False, server_default="other"),
        sa.Column("plausible_max_kg_per_trip", sa.Float(), nullable=False, server_default="5000.0"),
    )
    op.create_index("ix_fish_species_english_name", "fish_species", ["english_name"])
    op.create_index("ix_fish_species_marathi_name", "fish_species", ["marathi_name"])

    op.bulk_insert(
        fish_species_table,
        [
            {
                "id": s[0],
                "scientific_name": s[1],
                "english_name": s[2],
                "marathi_name": s[3],
                "category": s[4],
                "plausible_max_kg_per_trip": s[5],
            }
            for s in SEED_SPECIES
        ],
    )

    op.create_table(
        "fishing_trips",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("client_submission_id", sa.String(64), nullable=False, unique=True),
        sa.Column("contributor_id", sa.String(36), sa.ForeignKey("community_users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("trip_date", sa.Date(), nullable=False),
        sa.Column("departure_location", sa.String(160), nullable=False),
        sa.Column("departure_geom", _point(nullable=True), nullable=True),
        sa.Column("fishing_latitude", sa.Float(), nullable=False),
        sa.Column("fishing_longitude", sa.Float(), nullable=False),
        sa.Column("fishing_location", _point(nullable=False), nullable=False),
        sa.Column("grid_cell_id", sa.String(48), nullable=False),
        sa.Column("gps_source", sa.String(24), nullable=False, server_default="map_manual"),
        sa.Column("gps_accuracy_m", sa.Float(), nullable=True),
        sa.Column("return_location", sa.String(160), nullable=True),
        sa.Column("departure_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("return_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("fishing_duration_hours", sa.Float(), nullable=False),
        sa.Column("fishing_method", sa.String(64), nullable=False),
        sa.Column("boat_category", sa.String(64), nullable=False),
        sa.Column("is_zero_catch", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("total_catch_kg", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("cpue_kg_per_hour", sa.Float(), nullable=True),
        sa.Column("verification_status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("quality_score", sa.Float(), nullable=True),
        sa.Column("quality_flags_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("cross_validation_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("auto_env_context_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("reported_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("fishing_duration_hours > 0.0 AND fishing_duration_hours <= 168.0", name="ck_fishing_trips_duration"),
        sa.CheckConstraint("total_catch_kg >= 0.0", name="ck_fishing_trips_catch_kg"),
        sa.CheckConstraint(
            "verification_status IN ('pending', 'verified', 'rejected', 'flagged')",
            name="ck_fishing_trips_status",
        ),
        sa.CheckConstraint("gps_source IN ('gps', 'map_manual')", name="ck_fishing_trips_gps_source"),
    )
    op.create_index("ix_fishing_trips_client_submission_id", "fishing_trips", ["client_submission_id"])
    op.create_index("ix_fishing_trips_contributor_id", "fishing_trips", ["contributor_id"])
    op.create_index("ix_fishing_trips_trip_date", "fishing_trips", ["trip_date"])
    op.create_index("ix_fishing_trips_grid_cell_id", "fishing_trips", ["grid_cell_id"])
    op.create_index("ix_fishing_trips_verification_status", "fishing_trips", ["verification_status"])
    op.create_index("ix_fishing_trips_status_date", "fishing_trips", ["verification_status", "trip_date"])
    op.create_index("ix_fishing_trips_grid_status", "fishing_trips", ["grid_cell_id", "verification_status"])

    op.create_table(
        "fishing_catches",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("trip_id", sa.String(36), sa.ForeignKey("fishing_trips.id", ondelete="CASCADE"), nullable=False),
        sa.Column("species_id", sa.String(64), sa.ForeignKey("fish_species.id"), nullable=False),
        sa.Column("species_english", sa.String(120), nullable=False),
        sa.Column("species_marathi", sa.String(120), nullable=False),
        sa.Column("quantity_kg", sa.Float(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.CheckConstraint("quantity_kg >= 0.0", name="ck_fishing_catches_qty"),
    )
    op.create_index("ix_fishing_catches_trip_id", "fishing_catches", ["trip_id"])
    op.create_index("ix_fishing_catches_species_id", "fishing_catches", ["species_id"])

    op.create_table(
        "trip_observations",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("trip_id", sa.String(36), sa.ForeignKey("fishing_trips.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("sea_condition", sa.String(64), nullable=True),
        sa.Column("water_appearance", sa.String(64), nullable=True),
        sa.Column("weather_condition", sa.String(64), nullable=True),
        sa.Column("wind_condition", sa.String(64), nullable=True),
        sa.Column("unusual_observations", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
    )

    op.create_table(
        "trip_media",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("trip_id", sa.String(36), sa.ForeignKey("fishing_trips.id", ondelete="CASCADE"), nullable=False),
        sa.Column("storage_path", sa.String(255), nullable=False),
        sa.Column("media_type", sa.String(64), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256_hash", sa.String(64), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_trip_media_trip_id", "trip_media", ["trip_id"])

    op.create_table(
        "contribution_history",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("contributor_id", sa.String(36), sa.ForeignKey("community_users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("trip_id", sa.String(36), sa.ForeignKey("fishing_trips.id", ondelete="SET NULL"), nullable=True),
        sa.Column("points_awarded", sa.Integer(), nullable=False),
        sa.Column("reason_code", sa.String(48), nullable=False),
        sa.Column("reason", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("points_awarded >= 0", name="ck_contribution_history_points"),
        sa.UniqueConstraint("contributor_id", "trip_id", "reason_code", name="uq_contrib_trip_reason"),
    )
    op.create_index("ix_contribution_history_contributor_id", "contribution_history", ["contributor_id"])
    op.create_index("ix_contribution_history_trip_id", "contribution_history", ["trip_id"])

    op.create_table(
        "data_verification_logs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("trip_id", sa.String(36), sa.ForeignKey("fishing_trips.id", ondelete="CASCADE"), nullable=False),
        sa.Column("reviewer_id", sa.String(36), sa.ForeignKey("community_users.id"), nullable=False),
        sa.Column("previous_status", sa.String(20), nullable=False),
        sa.Column("new_status", sa.String(20), nullable=False),
        sa.Column("verification_notes", sa.Text(), nullable=True),
        sa.Column("snapshot_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_data_verification_logs_trip_id", "data_verification_logs", ["trip_id"])
    op.create_index("ix_data_verification_logs_reviewer_id", "data_verification_logs", ["reviewer_id"])


def downgrade() -> None:
    op.drop_table("data_verification_logs")
    op.drop_table("contribution_history")
    op.drop_table("trip_media")
    op.drop_table("trip_observations")
    op.drop_table("fishing_catches")
    op.drop_table("fishing_trips")
    op.drop_table("fish_species")
    op.drop_table("community_users")
