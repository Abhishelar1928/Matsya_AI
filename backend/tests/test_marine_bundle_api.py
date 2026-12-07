"""Tests for the ESP32-oriented GET /api/v1/marine_bundle endpoint."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.app.main import app


def test_marine_bundle_schema_bounds_and_honesty():
    with TestClient(app) as client:
        resp = client.get("/api/v1/marine_bundle")
        assert resp.status_code == 200
        body = resp.json()

        assert body["schema_version"] == "2.0"
        assert body["region"] == "Maharashtra Coast"
        assert isinstance(body["cells"], list)
        assert len(body["cells"]) <= 97

        for c in body["cells"]:
            assert 14.5 <= c["lat"] <= 21.5
            assert 70.0 <= c["lon"] <= 75.5
            assert 0 <= c["prob_tenths"] <= 1000
            assert 0 <= c["hab_pct"] <= 100
            assert c["tier"] in (0, 1, 2, 3)

        cond = body["conditions"]
        assert "has_live_wave" in cond
        assert "has_live_wind" in cond
        assert "has_live_sst" in cond
        assert "has_live_current" in cond
        assert len(cond["districts"]) == 5
        # Unavailable feeds must report False/UNAVAILABLE rather than fabricated numbers
        assert cond["has_live_sst"] is False
        assert cond["has_live_current"] is False
        assert cond["tide_state"] == "UNAVAILABLE"
