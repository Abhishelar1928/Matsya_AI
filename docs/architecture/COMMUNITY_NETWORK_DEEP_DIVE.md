# 15. Community Intelligence Network — Architecture & ML Isolation

> **Backend:** `backend/app/api/v1/community.py`, `admin_community.py`, `models/community.py`, `services/community/`  
> **Frontend:** `frontend/src/community/`, `frontend/src/pages/Community.tsx`  
> **Dev Store:** `scripts/dev-server/community_store.js`, `data/community_dev_store.json`  
> **ML Pipeline:** `ml/community/dataset_pipeline.py`, `ml/community/experimental_trainer.py`

---

## 15.1 Design Goals & Non-Negotiable Safeguards

Small-scale coastal fishing boats across Maharashtra typically do **not** transmit satellite AIS transponders, leaving a structural blind spot in GFW vessel-effort records. The **Community Intelligence Network** closes this gap ethically without compromising production predictions, user privacy, or scientific integrity:

1. **Model Isolation:** Frozen `Phase4_SpatioOcean_v1` weights remain the production baseline. Community records never automatically retrain or overwrite production models.
2. **k-Anonymity Privacy:** Individual trip GPS coordinates and contributor histories are visible only to the submitting fisherman and authenticated administrators (`RBAC`). Public map endpoints (`/api/v1/community/map/aggregated`) publish a `0.25°` cell aggregate **only** when it contains **`>= 3` verified reports from `>= 2` unique contributors**.
3. **Missing Data != Zero Activity:** Absence of reports is never imputed as zero fishing. Explicit zero-catch trips retain `activity = 1`, `effort_hours > 0`, and `CPUE = 0.0`.
4. **Non-Quantity Contribution Points:** Points never scale with reported catch weight — zero-catch reports earn identical catch-detail points as positive catches to avoid incentivizing fabricated weights.
5. **AIS Absence Rule:** Lack of matching GFW AIS tracks never automatically rejects small-scale artisanal boat reports during admin review or cross-validation.

---

## 15.2 Database Schema (PostgreSQL 16 + PostGIS 3.4)

Defined in `backend/app/models/community.py` and versioned via two Alembic migrations:
- `a9c4e2f1b801_add_community_intelligence_network.py` (core 8 tables + 16 seeded Maharashtra species)
- `b1d5f3a2c902_hardening_community_security_and_concurrency.py` (security & concurrency hardening)

```mermaid
erDiagram
    community_users ||--o{ fishing_trips : "submits"
    community_users ||--o{ contribution_history : "earns"
    community_users ||--o{ data_verification_logs : "reviews"
    fishing_trips ||--o{ fishing_catches : "records"
    fishing_trips ||--o{ trip_observations : "logs"
    fishing_trips ||--o{ trip_media : "attaches"
    fishing_trips ||--o{ data_verification_logs : "audited_by"
    fish_species ||--o{ fishing_catches : "classifies"
```

| Table | Key Columns & Constraints | Purpose |
|---|---|---|
| `community_users` | `id`, password hash (`PBKDF2-SHA256`), `role`, `consent_data_collection`, `consent_ml_training`, `reliability_score` | Contributor & admin accounts with explicit consent gates |
| `fish_species` | `id`, `scientific_name`, `english_name`, `marathi_name`, plausibility weight caps | Pre-seeded catalog of **16 Maharashtra commercial species** |
| `fishing_trips` | `id`, PostGIS `Geometry("POINT", srid=4326)`, `client_submission_id` (unique), `verification_status` (`pending`\|`verified`\|`rejected`\|`flagged`), `quality_score`, `auto_env_context_json` | Idempotent offline trip submission record with separated system context |
| `fishing_catches` | `trip_id`, `species_id`, `weight_kg` | Multi-species catch composition (supports explicit zero-catch) |
| `trip_observations` | `trip_id`, sea state / water / weather / wind fields | Optional skipper field observations |
| `trip_media` | `id`, `trip_id`, `storage_path` (outside static web roots) | Private photograph metadata served only via authorized route |
| `contribution_history` | `UniqueConstraint("contributor_id", "trip_id", "reason_code")` | Duplicate-proof non-quantity point ledger |
| `data_verification_logs` | `trip_id`, `reviewer_id`, pre-change snapshot JSON | Immutable admin verification audit trail |

---

## 15.3 Authentication, Security & Rate Limiting

- **Password Hashing:** `PBKDF2-SHA256` inside `backend/app/core/security.py`.
- **Bearer Tokens:** HMAC-SHA256 signed tokens using `COMMUNITY_AUTH_SECRET` (`>= 32` random bytes enforced in production via `Settings.validate_production_security()`).
- **Admin Bootstrap Guard:** `COMMUNITY_ALLOW_ADMIN_BOOTSTRAP` defaults to `"false"` in production; creating an initial admin requires an explicit `COMMUNITY_ADMIN_BOOTSTRAP_KEY`.
- **Proxy-Aware Rate Limiting:** Nginx enforces `10 req/min` (`burst=5`) on `/api/v1/community/auth/(register|login)` and `60 req/min` (`burst=30`) on `/api/`, paired with `COMMUNITY_TRUSTED_PROXY=true` inside FastAPI.
- **Private Media Isolation:** Uploaded images are stored under `COMMUNITY_MEDIA_DIR` (e.g., `/var/matsya/community_media`), blocked directly by Nginx (`location /var/matsya/ { return 404; }`), and served only via authenticated `GET /api/v1/community/media/{media_id}`.

---

## 15.4 Community API Surface (`/api/v1`)

| Method & Route | Auth | Purpose |
|---|---|---|
| `GET /community/species` | Public | 16 Maharashtra commercial species list (EN/MR/scientific) |
| `GET /community/map/aggregated` | Public | k-anonymous `0.25°` cell aggregates (`>=3` reports, `>=2` contributors) |
| `POST /community/auth/register` | Public | Contributor account creation (consent flags captured) |
| `POST /community/auth/login` | Public | Issues HMAC-SHA256 Bearer token |
| `GET /community/profile` | User | Account details, reliability score, consent status |
| `PATCH /community/profile/consent` | User | Opt in/out of data collection & ML training |
| `DELETE /community/account` | User | Account deletion workflow |
| `POST /community/trips` | User | Submit trip (`client_submission_id` enforces offline idempotency) |
| `GET /community/trips/me` | User | Authenticated contributor's own history |
| `GET /community/trips/{trip_id}` | Owner/Admin | Full trip detail |
| `PUT /community/trips/{trip_id}` | Owner | Edit pending trip submission |
| `POST /community/trips/{trip_id}/media` | Owner | Upload verification photo to private media dir |
| `GET /community/media/{media_id}` | Owner/Admin | Authorized photo retrieval |
| `GET /community/contributions` | User | Non-quantity contribution ledger |
| `GET /admin/community/pending` | Admin RBAC | Review queue |
| `GET /admin/community/trips/{trip_id}` | Admin RBAC | Detailed audit payload |
| `PATCH /admin/community/trips/{trip_id}/verify` | Admin RBAC | Approve/reject/flag with immutable audit log snapshot |
| `GET /admin/community/dataset/stats` | Admin RBAC | `operating_mode`, `bias_alerts`, `total_flagged` |
| `POST /admin/community/dataset/export` | Admin RBAC | Export verified ML-consented dataset snapshot |

---

## 15.5 Frontend Offline-First Community Portal (`frontend/src/community/`)

- **`CommunityAuth.tsx`:** Login/registration with explicit consent disclosures.
- **`TripSubmissionWizard.tsx`:** Mobile-first multi-step bilingual (English/Marathi) trip logger with explicit zero-catch toggle, multi-species picker, optional sea observations, and photo upload.
- **`LocationPickerMap.tsx`:** Leaflet coordinate picker for trip location selection.
- **`AdminVerificationPanel.tsx`:** RBAC moderation queue showing quality score, auto-attached forecast context, bias alerts, and dataset stats.
- **`communityDb.ts` & `communitySync.ts`:** IndexedDB queue storing offline submissions and syncing idempotently when back in harbour.
- **`community.test.tsx`:** Automated Vitest component tests covering auth, wizard, and offline sync states.

---

## 15.6 Isolated Experimental ML Pipeline & Promotion Gate

Implemented in `ml/community/dataset_pipeline.py` and `ml/community/experimental_trainer.py`, strictly governing when community data may influence predictions:

| Operating Mode | Activation Criteria | Production Behaviour |
|---|---|---|
| **`BASELINE_MODE`** | `< 20` verified trips OR `< 3` unique contributors | Serves frozen `Phase4_SpatioOcean_v1` exclusively |
| **`EXPERIMENTAL_MODE`** | `>= 20` verified trips across `>= 3` contributors | Runs group-isolated holdout evaluation alongside baseline; baseline remains live |
| **`COMMUNITY_ENHANCED_MODE`** | `check_model_promotion_gate()` passes: `>= 50` verified trips, `>= 5` contributors, `>= 10` sampled cells, zero blocking sampling-bias alerts, lower CPUE holdout error than baseline, gains across `>= 2` Maharashtra regions | Unlocked only after explicit review & gate pass |

### Automated Verification
Covered by `backend/tests/test_community_intelligence.py` and `backend/tests/test_community_postgis_e2e.py` (PostGIS spatial storage, RBAC isolation, k-anonymity enforcement, zero-catch preservation, non-quantity points, and idempotent retry semantics).
