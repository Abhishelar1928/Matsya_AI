# 14. Offline Expedition Mode PWA & Marine Geospatial Layers

> **Frontend Module:** `frontend/src/expedition/`  
> **Backend API:** `backend/app/api/v1/expedition.py`, `backend/app/services/expedition/`  
> **Offline Assets:** `backend/static/offline/`

---

## 14.1 Purpose & Maritime Offline Philosophy

Mobile cellular connectivity disappears within 5–15 km of the Maharashtra coastline. **MatsyaAI Offline Expedition Mode** turns a standard smartphone browser into a self-contained marine navigation PWA with IndexedDB voyage persistence, Service Worker asset precaching, local SafetyGate verification, emergency return routing, and idempotent post-voyage synchronization.

---

## 14.2 Five-Stage Expedition Workflow

```mermaid
flowchart LR
    A["1. Plan Expedition"] --> B["2. Download Package"]
    B --> C["3. At-Sea HUD"]
    C --> D["4. Catch & Field Log"]
    D --> E["5. Harbour Sync"]
    E -.->|"Idempotent Outbox Upload"| F["PostgreSQL / PostGIS"]
```

| Stage | Primary Component | Responsibilities |
|---|---|---|
| **1. Plan** | `PlanExpedition.tsx` | Select landing centre, pick INCOIS PFZ or custom offshore point, call `POST /api/v1/expedition/packages` |
| **2. Download** | `DownloadPackage.tsx` | Show component expiry times, request `navigator.storage.persist()`, cache offline vector/GeoJSON layers via Workbox |
| **3. At-Sea** | `AtSeaHud.tsx` | Leaflet chart (`basemapLayers.ts`), `CompassRose.tsx`, live GPS stats, emergency return harbour comparison, track recording every `30 s` or `50 m` |
| **4. Catch Log** | `CatchLog.tsx` | Offline bilingual EN/MR catch entry, species catalogue (`speciesCatalogue.ts`), weight, notes, auto-stamped GPS coordinates |
| **5. Sync** | `SyncStatus.tsx` | Batch upload (`BATCH_TRACK_POINTS = 2000`) via `expeditionSync.ts`, delta reconciliation back into IndexedDB |

---

## 14.3 Frontend Expedition Engine & IndexedDB Architecture

| File | Role |
|---|---|
| `engine/geodesy.ts` | Spherical geodesy: `haversineKm`, `initialBearingDeg`, `crossTrackKm`, `alongTrackKm`, `compassPoint`, `headingError`, `etaMinutes`, `routeProgress` |
| `engine/navigationEngine.ts` | Heading vs. COG separation, bearing & cross-track state transitions |
| `engine/offlineSafety.ts` | Client-side SafetyGate evaluating packaged IMD warnings & Open-Meteo hourly forecast |
| `engine/simulation.ts` | Great-circle route playback for dry-run harbour testing |
| `engine/voyageRecorder.ts` | Track, event, MOB, and anchor-state recording |
| `hooks/useGeolocation.ts` | `navigator.geolocation.watchPosition` with accuracy fallback, permission query, and Screen Wake Lock |
| `services/expeditionDb.ts` | `idb` wrapper (`matsya-expedition`) storing `packages`, `track_points`, `catches`, `observations`, and `settings` |
| `services/expeditionSync.ts` | Outbox uploader with conflict-safe `client_uuid` idempotency |
| `services/basemapLayers.ts` | `protomaps-leaflet` PMTiles loader with graceful graticule & GeoJSON contour fallback |
| `services/freshness.ts` | Timestamp provenance and staleness classifiers |

### Dedicated Expedition Unit Tests (`frontend/src/expedition/__tests__/`)
- `geodesy.test.ts` — Great-circle distances, bearings, cross-track math
- `navigationEngine.test.ts` — Target bearing, steering error, low-speed COG gating
- `offlineSafety.test.ts` — Warning override and stale-bulletin refusal
- `packageIntegrity.test.ts` — Manifest parsing and expiry logic
- `expeditionSync.test.ts` — Batch upload and duplicate ack handling
- `voyageRecorder.test.ts` — Track recording and replay state

---

## 14.4 Backend Expedition Services & Land-Mask Routing

| Module | Function |
|---|---|
| `backend/app/api/v1/expedition.py` | Exposes `GET /expedition/landing-centres`, `POST /expedition/packages`, `POST /expedition/sync` |
| `services/expedition/package_builder.py` | Assembles compact offline JSON package (`SCHEMA_VERSION = 1`), computes `earliest()` manifest expiry |
| `services/expedition/routing.py` | Great-circle legs with 10 km waypoints + `global_land_mask` (~1 km) check (`HARBOUR_EXCLUSION_KM = 3.0`) |
| `services/expedition/forecast.py` | Fetches 72 h Open-Meteo marine wave/swell & wind forecasts across route points |
| `services/expedition/sync.py` | PostgreSQL `INSERT ... ON CONFLICT (client_uuid) DO NOTHING` idempotent batch ingestion |
| `models/expedition.py` | Tables `expeditions`, `expedition_track_points`, `catch_records`, `field_observations` (Alembic `e7a1c0ffee01`) |

### Offshore Point Stepping (`_offshore_point`)
When computing marine forecasts for Maharashtra's coastal districts (`Palghar`, `Thane`, `Mumbai`, `Raigad`, `Ratnagiri`, `Sindhudurg`), `backend/app/api/v1/marine.py` steps westward in `0.02°` increments (up to 40 steps) until `is_on_land(lat, lon)` returns `False`, then adds `0.12°` offshore buffer so Open-Meteo returns true marine wave/swell grids instead of inland null cells.

---

## 14.5 Vite 8 Workbox PWA Caching & HTTPS Dev Certificates

Smartphone browsers restrict **GPS Geolocation** and **Service Workers** to secure origins (`HTTPS` or `localhost`). `frontend/vite.config.ts` automatically enables HTTPS whenever `frontend/certs/server.crt` and `server.key` exist (generated via `scripts/dev-https/generate-dev-certs.sh`) and exposes a dev-only CA download endpoint (`/dev-ca.crt` / `/dev-ca.der.crt`).

| Workbox Cache | URL Pattern | Strategy | Retention |
|---|---|---|---|
| **Precache App Shell** | `**/*.{js,css,html,svg,png,woff2}` | Precache | Max `6 MB` per file, `navigateFallback: /index.html` |
| `matsya-offline-assets` | `/api/v1/offline-assets/` | `CacheFirst` (`rangeRequests: true`) | `8` entries, `60 days` (PMTiles & GeoJSON) |
| `matsya-osm-tiles` | `^https://tile.openstreetmap.org/` | `CacheFirst` | `600` entries, `7 days` |
| `matsya-fonts` | `^https://fonts.(googleapis\|gstatic).com/` | `StaleWhileRevalidate` | `10` entries, `365 days` |
| `matsya-api` | `/api/v1/(map\|health\|sources)` | `NetworkFirst` (`8 s` timeout) | `10` entries, `24 hours` |

---

## 14.6 Shipped Offline Oceanographic & Hazard Layers (`backend/static/offline/`)

| Asset File | Size (Bytes) | Format | Description |
|---|---:|---|---|
| `bathymetry-contours.geojson` | `41,526` | GeoJSON | Maharashtra shelf depth contours (`10/20/50/100 m`+) |
| `sst-latest.png` | `30,678` | Raster PNG | Georeferenced Sea Surface Temperature field |
| `sst-latest.json` | `795` | JSON Meta | Bounds, timestamp & colour scale for SST overlay |
| `wave-swell-latest.geojson` | `16,385` | GeoJSON | Wave height & swell vectors |
| `ocean-currents-latest.geojson` | `12,691` | GeoJSON | Surface current velocity/direction arrows |
| `chlorophyll-latest.png` | `9,058` | Raster PNG | Georeferenced Chlorophyll-a bloom layer |
| `chlorophyll-latest.json` | `844` | JSON Meta | Bounds, timestamp & scale for Chl-a overlay |
| `ocean-layers-manifest.json` | `7,136` | JSON | Master catalog served by `GET /api/v1/marine/ocean-layers` |
| `marine-protected-areas.geojson` | `996` | GeoJSON | Coastal protected zones (incl. Malvan Marine Sanctuary) |
| `imd-district-warnings.json` | `811` | JSON | Cached district marine warning snapshot |
| `offshore-installations.geojson` | `509` | GeoJSON | Offshore platform hazard points |
| `shipping-lanes.geojson` | `469` | GeoJSON | Major vessel fairway corridors |
| `README.md` | `856` | Markdown | Optional PMTiles basemap generation instructions |

---

## 14.7 Known Architectural Limitations (Verified Audit)
- Direct great-circle lines check only ~1 km `global_land_mask` land crossings and **do not replace official NHO/ENC hydrographic charts** for reefs, wrecks, shoals, or buoyage.
- All mock landing centre coordinates in `backend/app/core/landing_centres.py` carry `verified=False` until field-surveyed.
- Browser background execution may pause `watchPosition` timers when phones sleep; persistent ESP32 hardware (`Chapter 17`) solves continuous wheelhouse tracking without browser suspension.
- Upstream INCOIS PFZ ingestion notes TLS certificate-chain caveats (`verify=False` fallback) recorded in the security review.
