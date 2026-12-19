# 18. Production Deployment, Verification Matrix & Reference Appendices

---

## 18.1 Production Docker & Nginx Stack (`docker-compose.prod.yml`)

MatsyaAI ships a hardened three-service production stack over an isolated internal bridge network (`matsya_internal`):

| Service | Image / Build | Persistent Volumes | Role & Healthcheck |
|---|---|---|---|
| **`db`** | `postgis/postgis:16-3.4` | `pgdata_prod:/var/lib/postgresql/data` | PostgreSQL 16 + PostGIS 3.4 with `pg_isready` (`10s` interval, `30s` start period) |
| **`backend`** | `docker/backend.Dockerfile` | `community_media_prod:/var/matsya/community_media` | FastAPI + Uvicorn (`4` workers, `--proxy-headers`, `ENVIRONMENT=production`, `COMMUNITY_ALLOW_ADMIN_BOOTSTRAP=false`) |
| **`proxy`** | `nginx:1.27-alpine` | `nginx.prod.conf`, TLS certs, `frontend/dist` (all `:ro`) | Ports `80/443`, HTTP→HTTPS redirect, TLS `1.2/1.3`, HSTS, rate limits |

### Edge Security Controls (`docker/nginx.prod.conf`)
- `Strict-Transport-Security: max-age=31536000; includeSubDomains`
- `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`
- `client_max_body_size 6m` (caps photo upload payloads)
- `location /var/matsya/ { return 404; }` (blocks direct static access to private community media)
- `limit_req_zone`: `10 req/min` (`burst=5`) on auth routes; `60 req/min` (`burst=30`) on general `/api/`

### Backup & Disaster Recovery
- Daily custom-format PostgreSQL dump: `pg_dump -h db -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -f "/backups/matsya_$(date +%F).dump"`
- Co-scheduled snapshot/rsync of `/var/matsya/community_media` so `trip_media.storage_path` stays consistent
- Restore verification drill against isolated staging DB (`pg_restore -d matsya_staging ...` + `alembic current`)

---

## 18.2 End-to-End Verification Matrix (Verified Results)

| Subsystem | Verification Command / Method | Latest Observed Result |
|---|---|---|
| **Backend API & SafetyGate Pytest** | `pytest backend/tests/test_marine_bundle_api.py backend/tests/test_phase4_integration.py backend/tests/test_prediction_provenance.py -v` | **`34 passed`**, `8 warnings` in `79.65s` |
| **Phase 4 Probability Audit** | `ml/evaluation/phase4_probability_audit.py` + `phase4_probability_audit.json` | Single-pass calibration verified (`diff = 0.0`), 2024 ROC-AUC `0.9254`, PR-AUC `0.5444`, ECE `0.006678` |
| **ESP32 Portrait Chartplotter** | `pio run -e esp32_chartplotter_v2` | **`SUCCESS`** — RAM `20.7%` (`67,992 B`), Flash `40.1%` (`1,262,905 B`) |
| **ESP32 Classic Landscape HUD** | `pio run -e esp32_garmin_classic` | **`SUCCESS`** — RAM `20.8%` (`68,128 B`), Flash `38.7%` (`1,216,225 B`) |
| **Physical Hardware Flash** | `pio run -e esp32_chartplotter_v2 -t upload --upload-port COM3` | **`SUCCESS`** — `1,269,488 B` written, `Hash of data verified`, RTS reset |
| **Live Dev Backend** | `node scripts/dev-server/local_api_server.js` (`:8000`) | **HTTP `200`** on `/api/v1/health` & `/api/v1/marine_bundle` (`171` baseline cells, `97` Phase 4 cells, `80` live INCOIS PFZ zones, live Open-Meteo marine & wind) |
| **Live Vite Frontend** | `npm run dev` (`https://localhost:5173/`) | **HTTPS `200`** (`vite` v8.2.2) |
| **GitHub Repository Sync** | `git push abhishelar main` (`Abhishelar1928/Matsya_AI`) | Pushed & verified (`ce6c0d42376d128601f03add2717dadf038713e8`) |

---

## 18.3 Appendix B — `/api/v1/marine_bundle` v2.0 Contract Reference

Endpoint served identically by **FastAPI** (`backend/app/api/v1/marine.py`) and **Local Dev Server** (`scripts/dev-server/local_api_server.js`):

| Top-Level Key | Type | Description |
|---|---|---|
| `schema_version` | `string` | `"2.0"` (firmware accepts `"1.0"` or `"2.0"`) |
| `generated_at` | `string` (ISO-8601 UTC) | Bundle assembly timestamp |
| `valid_until` | `string` | Earliest forecast expiry or `"UNAVAILABLE"` |
| `region` | `string` | `"Maharashtra Coast"` |
| `source` | `string` | Data source attribution string |
| `provenance` | `object` | `model_version`, `prediction_mode`, `prediction_timestamp`, `pfz_status`, `forecast_status` |
| `conditions` | `object` | Live flags (`has_live_wave`, `has_live_wind`, `has_live_sst`, `has_live_current`, `is_stale`), `wave_height_m`, `wave_period_s`, `wind_knots`, `wind_dir_cardinal`, `sst_c`, `thermal_front`, `current_knots`, `current_dir_deg`, `current_dir_cardinal`, `tide_state`, `optimal_window`, `forecast_time`, `valid_until`, `sunrise_ist`, `sunset_ist`, `safety_status`, `advisory_source`, `districts[5]` |
| `cells` | `array` (max `97`) | Each item: `lat`, `lon`, `prob_tenths` (`0..1000`), `hab_pct` (`0..100`), `tier` (`0..3`), `dist_km_x10`, `consistency_years` (`0..5`) |
| `pfz` | `array` (max `32`) | Official INCOIS PFZ markers: `name`, `lat`, `lon` |
| `spots` | `array` (`6`) | Backward-compatible top-6 fishing cells: `id`, `name`, `species`, `lat`, `lon`, `confidence_pct`, `depth_m` |

### Strict Honesty & Validation Rules Enforced on ESP32
- Rejects payloads missing `schema_version` or containing out-of-bounds coordinates outside Maharashtra (`14.5..21.5°N`, `70.0..75.5°E`).
- Unavailable weather feeds MUST return `false` / `0.0` / `"UNAVAILABLE"` — never placeholder numbers.
- Writes incoming JSON to `/marine_data.tmp`, re-opens to verify exact byte length and leading `{`, then atomically replaces `/marine_data.json` while keeping the previous valid cache intact on any error.
- `WifiRadioOffGuard` unconditionally executes `WiFi.disconnect(true, true); WiFi.mode(WIFI_OFF); btStop();` on sync exit to protect battery endurance at sea.

---

## 18.4 Operational Honesty & Known Limitations Summary
1. **Model Target:** Forecasts apparent AIS fishing activity (`> 1.0 h`), never guaranteed fish biomass or catch.
2. **External Hardware Buses:** Depth sounder, AIS receiver, barometer, and alarm buzzer are not attached on the current ESP32 bench setup and are reported honestly as `NOT CONNECTED` on `System Diags` (`2/2 EXT`).
3. **GNSS Requirement:** Anchor Watch refuses to arm without a valid outdoor GPS fix; coast/MPA distance reports `--` indoors.
4. **Hydrographic Charts:** Great-circle routing and simplified 51-vertex vector shorelines are decision-support aids and do **not** replace official NHO/ENC navigation charts.
5. **Local Secrets:** `.env` and `firmware/src/secrets.h` are intentionally excluded from Git via `.gitignore`.
