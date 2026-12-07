"""harden community security concurrency and media deduplication

Revision ID: b1d5f3a2c902
Revises: a9c4e2f1b801
Create Date: 2026-12-05 02:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "b1d5f3a2c902"
down_revision: Union[str, None] = "a9c4e2f1b801"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "community_users",
        sa.Column("token_version", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column(
        "fishing_trips",
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_fishing_trips_fishing_location ON fishing_trips USING GIST (fishing_location)"
    )
    op.create_unique_constraint(
        "uq_trip_media_trip_sha256",
        "trip_media",
        ["trip_id", "sha256_hash"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_trip_media_trip_sha256", "trip_media", type_="unique")
    op.execute("DROP INDEX IF EXISTS idx_fishing_trips_fishing_location")
    op.drop_column("fishing_trips", "version")
    op.drop_column("community_users", "token_version")
