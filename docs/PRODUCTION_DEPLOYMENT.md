# MatsyaAI Community Intelligence Network — Production Deployment Runbook

## 1. Pre-Flight Security Checklist
- Set `ENVIRONMENT=production` in `.env.prod` (enforced fail-closed check in `Settings.validate_production_security()`).
- Generate a random >=32-byte `COMMUNITY_AUTH_SECRET` via `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
- Keep `COMMUNITY_ALLOW_ADMIN_BOOTSTRAP=false` in production (enable only briefly with a strong key when creating the first administrator account, then disable and restart).
- Configure exact HTTPS `CORS_ORIGINS` (`["https://your-domain"]`).
- Ensure private photograph storage (`COMMUNITY_MEDIA_DIR=/var/matsya/community_media`) is mounted on persistent storage **outside** Nginx/FastAPI public static directories.

---

## 2. PostgreSQL + PostGIS Setup & Migrations
Inside the backend container or environment with `PYTHONPATH` set to the repository root:
```bash
export PYTHONPATH=/app
export DATABASE_URL="postgresql+asyncpg://$POSTGRES_USER:$POSTGRES_PASSWORD@db:5432/$POSTGRES_DB"
cd backend
alembic upgrade head
```
Verify PostGIS spatial index and seeded species:
```sql
SELECT PostGIS_Version();
SELECT COUNT(*) FROM fish_species; -- expected: 16
SELECT indexname FROM pg_indexes WHERE tablename = 'fishing_trips';
```

---

## 3. HTTPS Reverse Proxy & Rate Limiting
Deploy behind [docker/nginx.prod.conf](file:///d:/matsya%20ai/Matsya_AI/docker/nginx.prod.conf) using [docker-compose.prod.yml](file:///d:/matsya%20ai/Matsya_AI/docker-compose.prod.yml):
- Enforces TLS 1.2/1.3, `HSTS`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`.
- Applies `limit_req_zone` at the proxy edge (`10 req/min` on auth endpoints, `60 req/min` on API routes) backed by `COMMUNITY_TRUSTED_PROXY=true` inside FastAPI.
- If running >1 Uvicorn worker behind multiple hosts, configure Redis-backed rate limiting at the API gateway or Nginx upstream.

---

## 4. Backup & Disaster Recovery
- **PostgreSQL Daily Snapshot (`pg_dump` custom format):**
```bash
pg_dump -h db -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -f "/backups/matsya_$(date +%F).dump"
```
- **Private Media Backup:** Rsync/snapshot `/var/matsya/community_media` alongside daily DB backups so `trip_media.storage_path` stays consistent.
- **Restore Verification Drill:** Restore into an isolated staging PostGIS database (`pg_restore -d matsya_staging matsya_YYYY-MM-DD.dump`) and verify `SELECT COUNT(*) FROM fishing_trips;` + `alembic current`.

---

## 5. Logging & Monitoring
- FastAPI uses `structlog` structured logging (`LOG_LEVEL=INFO`).
- Monitor:
  - HTTP `401` / `403` / `429` spikes on `/api/v1/community/auth/*` and `/api/v1/admin/community/*`.
  - `GET /api/v1/health` database connectivity check.
  - Periodic inspection of `GET /api/v1/admin/community/dataset/stats` (`bias_alerts`, `operating_mode`, `total_flagged`).
