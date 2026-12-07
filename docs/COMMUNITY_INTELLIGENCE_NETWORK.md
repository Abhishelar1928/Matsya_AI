# MatsyaAI — Community Intelligence Network Documentation

## 1. Overview & Architecture
The **MatsyaAI Community Intelligence Network** enables Maharashtra coastal fishermen to log verified fishing trips (including explicit zero-catch trips) via an offline-capable mobile-first English/Marathi workflow, supports administrator verification and bias auditing, displays privacy-aggregated community reports on the Marine Map, and feeds strictly verified, ML-consented records into an isolated experimental ML pipeline.

### Architectural Guarantees
- **Model Isolation & Safe Fallback:** Frozen Phase 4 artifacts ([backend/app/ml/artifacts/](file:///d:/matsya%20ai/Matsya_AI/backend/app/ml/artifacts/phase4_metadata.json)) remain the production baseline. Community data never automatically retrains or replaces production weights.
- **Privacy & k-Anonymity:** Individual trip GPS coordinates and trip histories are restricted to the contributing fisherman and authenticated administrators (`RBAC`). Public map endpoints (`/api/v1/community/map/aggregated`) publish `0.25°` cell aggregates only when a cell has `>= 3` verified reports from `>= 2` unique contributors.
- **Missing Data != Zero Activity:** Absent community reports are never treated as zero fishing activity. Explicit zero-catch trips preserve `activity = 1`, `effort_hours > 0`, and `CPUE = 0.0`.
- **Non-Quantity Points:** Contribution points never scale with catch weight (zero-catch reports earn identical catch-detail points as positive catches).
- **AIS Absence Rule:** Absence of GFW AIS tracks never invalidates small-scale boat reports during cross-validation.

---

## 2. Database Schema & Migrations
ORM models in [backend/app/models/community.py](file:///d:/matsya%20ai/Matsya_AI/backend/app/models/community.py) and Alembic migration [a9c4e2f1b801_add_community_intelligence_network.py](file:///d:/matsya%20ai/Matsya_AI/backend/alembic/versions/a9c4e2f1b801_add_community_intelligence_network.py):
- `community_users` — contributor/admin accounts, PBKDF2-SHA256 hashes, consent flags (`consent_data_collection`, `consent_ml_training`), reliability score.
- `fish_species` — pre-seeded with 16 Maharashtra commercial species (`scientific_name`, `english_name`, `marathi_name`, plausibility caps).
- `fishing_trips` — PostGIS `Geometry("POINT", srid=4326)`, `client_submission_id` unique key for offline idempotency, `verification_status` (`pending` | `verified` | `rejected` | `flagged`), `quality_score` (separate from fishing probability), `auto_env_context_json` (explicitly separated system forecast context).
- `fishing_catches` — normalized multi-species catch breakdown (`kg`).
- `trip_observations` — optional sea/water/weather/wind observations.
- `trip_media` — private photograph metadata stored outside static web roots (`data/community_media/`).
- `contribution_history` — duplicate-proof point awards (`UniqueConstraint("contributor_id", "trip_id", "reason_code")`).
- `data_verification_logs` — immutable reviewer audit log with pre-change snapshots.

Run migration against PostgreSQL + PostGIS:
```powershell
cd backend
alembic upgrade head
```

---

## 3. Environment Variables & Deployment Configuration
Set in `.env` before production deployment:
- `COMMUNITY_AUTH_SECRET`: Strong random 32+ byte secret for HMAC-SHA256 Bearer tokens (replace dev default).
- `COMMUNITY_ADMIN_BOOTSTRAP_KEY`: Secret key required to create administrator accounts via `/api/v1/community/auth/register`.
- `COMMUNITY_MEDIA_DIR`: Private local/object storage directory outside public static mounts (default `data/community_media`).
- `COMMUNITY_MIN_AGGREGATE_REPORTS`: Minimum verified reports per `0.25°` cell before public display (default `3`).
- `COMMUNITY_MIN_AGGREGATE_CONTRIBUTORS`: Minimum unique contributors per `0.25°` cell before public display (default `2`).

---

## 4. API Reference (`/api/v1`)
- **Public / Authenticated Fisherman:**
  - `GET /community/species`
  - `GET /community/map/aggregated` (k-anonymous public layer)
  - `POST /community/auth/register`, `POST /community/auth/login`
  - `GET /community/profile`, `PATCH /community/profile/consent`, `DELETE /community/account`
  - `POST /community/trips`, `GET /community/trips/me`, `GET /community/trips/{trip_id}`, `PUT /community/trips/{trip_id}`
  - `POST /community/trips/{trip_id}/media`, `GET /community/media/{media_id}`
  - `GET /community/contributions`
- **Admin RBAC Only:**
  - `GET /admin/community/pending`
  - `GET /admin/community/trips/{trip_id}`
  - `PATCH /admin/community/trips/{trip_id}/verify`
  - `GET /admin/community/dataset/stats`
  - `POST /admin/community/dataset/export`

---

## 5. Isolated ML Dataset & Safe Operating Modes
Implemented in [dataset_pipeline.py](file:///d:/matsya%20ai/Matsya_AI/ml/community/dataset_pipeline.py) and [experimental_trainer.py](file:///d:/matsya%20ai/Matsya_AI/ml/community/experimental_trainer.py):
- **Safe Operating Modes:**
  - `BASELINE_MODE`: Active whenever verified community data is insufficient (`< 20` verified trips or `< 3` contributors). Uses frozen Phase 4 baseline exclusively.
  - `EXPERIMENTAL_MODE`: Active when `>= 20` verified trips exist across `>= 3` contributors, running group-isolated holdout evaluation while keeping baseline predictions active in production.
  - `COMMUNITY_ENHANCED_MODE`: Unlocked only when `check_model_promotion_gate()` passes (`>= 50` verified trips, `>= 5` contributors, `>= 10` sufficiently sampled cells, zero blocking sampling-bias alerts, lower CPUE holdout error than baseline, and gains across `>= 2` Maharashtra regions).
