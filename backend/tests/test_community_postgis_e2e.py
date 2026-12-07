"""
MatsyaAI Maharashtra — Real PostgreSQL + PostGIS Integration & Security E2E Suite.

Executes against a real PostgreSQL + PostGIS instance specified by `DATABASE_URL`
(e.g. `postgresql+asyncpg://postgres@127.0.0.1:5433/matsya_audit`).
Skipped automatically only when `MATSYA_RUN_PG_E2E` is not enabled.
"""

from __future__ import annotations

import os
from pathlib import Path
import uuid

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

RUN_PG_E2E = os.environ.get("MATSYA_RUN_PG_E2E", "0") == "1"
pytestmark = pytest.mark.skipif(
    not RUN_PG_E2E,
    reason="Set MATSYA_RUN_PG_E2E=1 with live PostgreSQL+PostGIS DATABASE_URL to execute.",
)


def _jpeg_with_fake_exif() -> bytes:
    """Minimal valid JPEG bytes containing a synthetic APP1 EXIF GPS segment."""
    soi = b"\xff\xd8"
    app0 = b"\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    exif_payload = b"Exif\x00\x00FAKE_GPS_16.92N_73.12E_DEVICE_SERIAL"
    app1_len = (len(exif_payload) + 2).to_bytes(2, "big")
    app1 = b"\xff\xe1" + app1_len + exif_payload
    sof_sos_eoi = b"\xff\xdb\x00\x05\x00\x01\x02\xff\xda\x00\x04\x00\x01\xff\xd9"
    return soi + app0 + app1 + sof_sos_eoi


@pytest.mark.asyncio(loop_scope="session")
async def test_postgresql_postgis_schema_migrations_and_e2e_lifecycle(tmp_path, monkeypatch):
    from backend.app.core import database as db_mod
    from backend.app.core.config import settings
    from backend.app.main import app

    db_url = os.environ["DATABASE_URL"]
    monkeypatch.setattr(settings, "COMMUNITY_MEDIA_DIR", str(tmp_path / "media"))
    monkeypatch.setattr(settings, "COMMUNITY_ALLOW_ADMIN_BOOTSTRAP", True)
    monkeypatch.setattr(settings, "COMMUNITY_MIN_AGGREGATE_REPORTS", 5)
    monkeypatch.setattr(settings, "COMMUNITY_MIN_AGGREGATE_CONTRIBUTORS", 3)
    monkeypatch.setattr(settings, "COMMUNITY_PUBLIC_DELAY_HOURS", 72)

    test_engine = create_async_engine(db_url, poolclass=NullPool)
    test_session_maker = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)

    async def _override_get_db():
        async with test_session_maker() as s:
            yield s

    app.dependency_overrides[db_mod.get_db] = _override_get_db

    try:
        # 1. Verify schema parity, PostGIS GIST index, and 16 seeded fish_species rows
        async with test_engine.connect() as conn:
            ext_ver = (await conn.execute(text("SELECT PostGIS_Version()"))).scalar_one()
            assert ext_ver

            tables_res = await conn.execute(
                text("SELECT table_name FROM information_schema.tables WHERE table_schema='public'")
            )
            table_names = {r[0] for r in tables_res.fetchall()}
            expected_tables = {
                "community_users",
                "fish_species",
                "fishing_trips",
                "fishing_catches",
                "trip_observations",
                "trip_media",
                "contribution_history",
                "data_verification_logs",
            }
            assert expected_tables.issubset(table_names)

            species_cnt = (await conn.execute(text("SELECT COUNT(*) FROM fish_species"))).scalar_one()
            assert species_cnt == 16

            idx_res = await conn.execute(
                text(
                    "SELECT indexname, indexdef FROM pg_indexes WHERE tablename='fishing_trips' AND indexdef ILIKE '%gist%'"
                )
            )
            assert len(idx_res.fetchall()) >= 1

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="https://test") as client:
            # Security headers check
            h_resp = await client.get("/api/v1/health")
            assert h_resp.headers.get("X-Content-Type-Options") == "nosniff"
            assert h_resp.headers.get("X-Frame-Options") == "DENY"

            # 2. Auth, consent enforcement, and wrong-key admin rejection
            no_consent = await client.post(
                "/api/v1/community/auth/register",
                json={
                    "username": f"nc_{uuid.uuid4().hex[:6]}",
                    "password": "Password123",
                    "display_name": "No Consent",
                    "consent_data_collection": False,
                    "consent_ml_training": False,
                },
            )
            assert no_consent.status_code == 400

            bad_adm = await client.post(
                "/api/v1/community/auth/register",
                json={
                    "username": f"badadm_{uuid.uuid4().hex[:6]}",
                    "password": "Password123",
                    "display_name": "Bad Admin",
                    "consent_data_collection": True,
                    "admin_bootstrap_key": "wrong-key",
                },
            )
            assert bad_adm.status_code == 403

            u_a = f"fisher_a_{uuid.uuid4().hex[:6]}"
            reg_a = await client.post(
                "/api/v1/community/auth/register",
                json={
                    "username": u_a,
                    "password": "FisherPass123",
                    "display_name": "Fisher A",
                    "home_district": "Ratnagiri",
                    "preferred_language": "en",
                    "consent_data_collection": True,
                    "consent_ml_training": True,
                },
            )
            assert reg_a.status_code == 201
            tok_a = reg_a.json()["access_token"]
            hdr_a = {"Authorization": f"Bearer {tok_a}"}

            u_b = f"fisher_b_{uuid.uuid4().hex[:6]}"
            reg_b = await client.post(
                "/api/v1/community/auth/register",
                json={
                    "username": u_b,
                    "password": "FisherPass123",
                    "display_name": "Fisher B",
                    "home_district": "Sindhudurg",
                    "preferred_language": "mr",
                    "consent_data_collection": True,
                    "consent_ml_training": True,
                },
            )
            assert reg_b.status_code == 201
            tok_b = reg_b.json()["access_token"]
            hdr_b = {"Authorization": f"Bearer {tok_b}"}

            # 3. Trip creation + offline duplicate idempotency + EXIF-stripped media upload
            sub_id = str(uuid.uuid4())
            trip_payload = {
                "client_submission_id": sub_id,
                "trip_date": "2025-11-15",
                "departure_location": "Ratnagiri - Mirkarwada",
                "fishing_latitude": 16.9123,
                "fishing_longitude": 73.1123,
                "gps_source": "gps",
                "fishing_duration_hours": 4.0,
                "fishing_method": "gillnet",
                "boat_category": "motorized_small",
                "is_zero_catch": False,
                "catches": [{"species_id": "pomfret_silver", "quantity_kg": 40.0}],
            }
            cr1 = await client.post("/api/v1/community/trips", headers=hdr_a, json=trip_payload)
            assert cr1.status_code == 201
            assert cr1.headers.get("Cache-Control") == "private, no-store"
            trip_a = cr1.json()["trip"]
            assert trip_a["verification_status"] == "pending"
            assert trip_a["version"] == 1

            # Duplicate retry with same client_submission_id must deduplicate
            cr_dup = await client.post("/api/v1/community/trips", headers=hdr_a, json=trip_payload)
            assert cr_dup.status_code == 201
            assert cr_dup.json()["deduplicated"] is True
            assert cr_dup.json()["trip"]["id"] == trip_a["id"]

            # Media upload with synthetic EXIF GPS marker -> strip EXIF + dedup retry
            jpeg_bytes = _jpeg_with_fake_exif()
            m1 = await client.post(
                f"/api/v1/community/trips/{trip_a['id']}/media",
                headers=hdr_a,
                files={"file": ("catch.jpg", jpeg_bytes, "image/jpeg")},
            )
            assert m1.status_code == 201
            assert m1.json()["deduplicated"] is False
            media_id = m1.json()["media"]["id"]

            m1_dup = await client.post(
                f"/api/v1/community/trips/{trip_a['id']}/media",
                headers=hdr_a,
                files={"file": ("catch.jpg", jpeg_bytes, "image/jpeg")},
            )
            assert m1_dup.status_code == 201
            assert m1_dup.json()["deduplicated"] is True

            # Verify stored media on disk has synthetic EXIF GPS stripped
            dl_a = await client.get(f"/api/v1/community/media/{media_id}", headers=hdr_a)
            assert dl_a.status_code == 200
            assert b"FAKE_GPS_16.92N" not in dl_a.content

            # 4. Cross-user authorization & privilege escalation tests
            assert (await client.get(f"/api/v1/community/trips/{trip_a['id']}", headers=hdr_b)).status_code == 403
            assert (await client.put(f"/api/v1/community/trips/{trip_a['id']}", headers=hdr_b, json=trip_payload)).status_code == 403
            assert (await client.get(f"/api/v1/community/media/{media_id}", headers=hdr_b)).status_code == 403
            assert (await client.get("/api/v1/admin/community/pending", headers=hdr_a)).status_code == 403

            # 5. Optimistic concurrency check on PUT
            stale_put = await client.put(
                f"/api/v1/community/trips/{trip_a['id']}",
                headers=hdr_a,
                json={**trip_payload, "expected_version": 999, "fishing_duration_hours": 5.0},
            )
            assert stale_put.status_code == 409

            good_put = await client.put(
                f"/api/v1/community/trips/{trip_a['id']}",
                headers=hdr_a,
                json={**trip_payload, "expected_version": 1, "fishing_duration_hours": 5.0},
            )
            assert good_put.status_code == 200
            assert good_put.json()["trip"]["version"] == 2

            # 6. Admin verification & duplicate-proof point awards
            reg_adm = await client.post(
                "/api/v1/community/auth/register",
                json={
                    "username": f"adm_{uuid.uuid4().hex[:6]}",
                    "password": "AdminPass123!",
                    "display_name": "Audit Admin",
                    "consent_data_collection": True,
                    "admin_bootstrap_key": settings.COMMUNITY_ADMIN_BOOTSTRAP_KEY,
                },
            )
            assert reg_adm.status_code == 201
            hdr_adm = {"Authorization": f"Bearer {reg_adm.json()['access_token']}"}

            ver_resp = await client.patch(
                f"/api/v1/admin/community/trips/{trip_a['id']}/verify",
                headers=hdr_adm,
                json={"new_status": "verified", "verification_notes": "Verified in PG E2E", "expected_version": 2},
            )
            assert ver_resp.status_code == 200
            assert ver_resp.json()["points_awarded"] == 30  # 10 trip + 5 catch + 10 GPS + 5 photo

            # Re-verifying same trip never allocates duplicate points
            ver_dup = await client.patch(
                f"/api/v1/admin/community/trips/{trip_a['id']}/verify",
                headers=hdr_adm,
                json={"new_status": "verified", "verification_notes": "Re-verify"},
            )
            assert ver_dup.status_code == 200
            assert ver_dup.json()["points_awarded"] == 0

            # Admin dataset stats & export verify verified+consented isolation
            exp_resp = await client.post("/api/v1/admin/community/dataset/export", headers=hdr_adm)
            assert exp_resp.status_code == 200
            assert exp_resp.json()["verified_ml_consented_count"] >= 1

            # 7. Public privacy map suppresses fresh submission (72h delay) AND single-contributor cell (<5 reports, <3 contributors)
            agg_resp = await client.get("/api/v1/community/map/aggregated")
            assert agg_resp.status_code == 200
            assert agg_resp.json()["published_cell_count"] == 0
            assert agg_resp.json()["delayed_pending_privacy_window_count"] >= 1

            monkeypatch.setattr(settings, "COMMUNITY_PUBLIC_DELAY_HOURS", 0)
            agg_nodelay = await client.get("/api/v1/community/map/aggregated")
            assert agg_nodelay.status_code == 200
            assert agg_nodelay.json()["published_cell_count"] == 0
            assert agg_nodelay.json()["suppressed_insufficient_cell_count"] >= 1

            # 8. Logout token revocation
            logout_b = await client.post("/api/v1/community/auth/logout", headers=hdr_b)
            assert logout_b.status_code == 200
            assert (await client.get("/api/v1/community/profile", headers=hdr_b)).status_code == 401

            # 9. Account deletion scrubs GPS, removes photo file, revokes token, excludes from export
            del_a = await client.delete("/api/v1/community/account", headers=hdr_a)
            assert del_a.status_code == 200
            assert (await client.get("/api/v1/community/profile", headers=hdr_a)).status_code == 401
            assert list((tmp_path / "media").glob("*")) == []

            async with test_engine.connect() as conn:
                row = (
                    await conn.execute(
                        text("SELECT is_deleted, fishing_latitude, departure_location FROM fishing_trips WHERE id=:id"),
                        {"id": trip_a["id"]},
                    )
                ).first()
                assert row is not None
                assert row[0] is True
                assert row[2] == "Deleted Account"
                assert row[1] == pytest.approx(16.875, abs=1e-4)  # Scrubbed from 16.9123 to cell centroid

    finally:
        app.dependency_overrides.clear()
        await test_engine.dispose()
        await db_mod.engine.dispose()
