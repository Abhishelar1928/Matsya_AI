# 🐟 MatsyaAI Maharashtra

**Integrated Marine Decision-Support Platform, Offline Expedition PWA & ESP32 Hardware Chartplotter for Maharashtra's Coastal Waters**

MatsyaAI combines official oceanographic and meteorological feeds (INCOIS PFZ, IMD coastal advisories, CMEMS currents, NASA MUR SST, NOAA VIIRS Chlorophyll-*a*, GEBCO 30 arc-second bathymetry, and 5-year Global Fishing Watch v3 effort data) with an offline-first web application and a dedicated **ESP32 physical marine chartplotter** to answer three critical questions for coastal fishermen across Maharashtra:

1. **Is it safe to go to sea right now?** *(Evaluated by an independent deterministic SafetyGate — never overridden by fishing predictions)*
2. **Where are the highest-probability, fuel-efficient fishing zones today?** *(97 calibrated `0.25°` Phase 4 SpatioOcean grid cells + official INCOIS PFZ advisories)*
3. **How do I navigate there and return safely with zero internet connectivity offshore?** *(Offline Expedition PWA + 4-button Garmin-inspired ESP32 hardware navigator)*

---

## System Architecture

```text
Official & Satellite Sources (INCOIS PFZ · IMD · GEBCO · MUR SST · VIIRS Chl-a · CMEMS · GFW v3)
        │
        ▼
  Data Ingestion & Validation Pipeline (data_pipeline/ · backend/app/services/)
        │
        ▼
  PostgreSQL 16 + PostGIS 3.4  &  Offline GeoJSON / Snapshot Store
        │
        ├──► Phase 4 SpatioOcean ML Engine (97 × 0.25° Maharashtra Cells, Dual Platt Calibration)
        └──► Independent SafetyGate Engine (Wave / Wind / IMD Warnings / Shore / MPA Rules)
        │
        ▼
  FastAPI Backend (/api/v1/*  &  /api/v1/marine_bundle for Hardware Sync)
        │
        ├───────────────────────────────┬───────────────────────────────┐
        ▼                               ▼                               ▼
  React 19 + Leaflet Web App      Offline Expedition PWA         ESP32 Marine Chartplotter
  (Bilingual EN/MR + Community)   (IndexedDB + Catch Sync)       (240×320 ST7789 + GPS + Compass)
```

---

## Key Platform Highlights

### 1. Phase 4 SpatioOcean Prediction Engine (`ml/`, `backend/app/ml/`)
- Covers **97 coastal and offshore `0.25°` grid cells** spanning Maharashtra from **Dahanu / Palghar (`20.3° N`)** south to the **Sindhudurg / Goa border (`15.3° N`)**.
- Trained and audited on **5-year Global Fishing Watch (GFW v3)** activity records fused with **30 arc-sec GEBCO bathymetry**, slope/shelf gradients, **MUR Sea Surface Temperature (SST)** thermal fronts, **VIIRS Chlorophyll-*a***, and ocean surface currents.
- Strict temporal/spatial leakage validation (`ml/evaluation/leakage_validator.py`) and **dual Platt probability calibration** delivering ranked activity tiers (`HIGH`, `MODERATE`, `LOW`), habitat suitability scores, and multi-year historical consistency.

### 2. Independent Marine SafetyGate
- Evaluates sea safety independently of ML fishing scores using configurable wave height, wind speed, swell period, official IMD coastal advisories, coastline proximity, and **Marine Protected Area (MPA)** boundaries (including **Malvan Marine Sanctuary**).
- Enforces strict data-freshness rules: **stale or expired weather/advisories are explicitly badged and never presented as live safe conditions.**

### 3. Bilingual Web Platform, Expedition Mode & Community Network (`frontend/`)
- **Interactive Marine Map:** Multi-layer Leaflet chart displaying the 97 Phase 4 prediction cells, official INCOIS PFZ markers, 9 canonical Maharashtra landing centres, GEBCO `10m / 20m / 50m / 100m` depth contours, SST/Chl-*a* rasters, ocean current vectors, and MPAs.
- **Offline Expedition PWA (`#expedition`):** Pre-departure route & 72-hour forecast packaging, offline IndexedDB map caching, live GPS & compass helm HUD, cross-track error, offline catch logging, and idempotent harbour sync (`POST /api/v1/expedition/sync`).
- **Fisherman Community Network:** District-scoped coastal observations, catch reports, and peer hazard sharing.
- **Bilingual UI:** Full English (`EN`) and Marathi (`मराठी`) localization across six coastal districts (**Palghar, Thane, Mumbai, Raigad, Ratnagiri, Sindhudurg**).

### 4. ESP32 Hardware Marine Chartplotter (`firmware/`)
A standalone embedded chartplotter engineered in C++ (PlatformIO / Arduino framework) for open-boat operation without cellular coverage:
- **2.8-inch `240×320` ST7789 SPI TFT UI:** Flicker-free double-strip (`240×160` RGB565 `TFT_eSprite`) rendering using only `20.7%` static RAM (`~68 KB / 320 KB`), with **At-Sea Dark**, **Daylight Sun**, and **Night-Watch Red** themes.
- **9 Primary Views + 5 Tactical Overlays:**
  1. Animated MatsyaAI Hero Home Screen (`MSCR_HOME`) with live `GPS / MAG / SD` hardware status
  2. Coast & SafetyGate Overview (`MSCR_OVERVIEW`) with 5 coastal district wave bars
  3. Vector Marine Chart (`MSCR_MARINE_CHART`) — 51-vertex Maharashtra coastline, islands, shaded `10/20/50/100m` bathymetry, 97 hatched Phase 4 cells, PFZ markers, 9 harbours, Malvan MPA, breadcrumb track, and directional boat chevron
  4. Ranked AI Fishing Zones & Decision Assistant (`MSCR_HOTSPOTS`) with 7 filter modes
  5. Declination-Corrected Compass & Steering HUD (`MSCR_COMPASS_NAV`) with COG fallback
  6. Sea & Weather Conditions (`MSCR_SEA_CONDITIONS`) — 6 marine telemetry cards
  7. Harbour Wi-Fi Sync (`MSCR_HARBOUR_SYNC`) — Core-0 TLS sync against `/api/v1/marine_bundle` with atomic SD/NVS fallback and automatic `WIFI_OFF` battery protection
  8. 10-Second Figure-8 Magnetometer Calibration (`MSCR_COMPASS_CAL`)
  9. 20-Item Layers, Units, Thresholds & QA Fault-Preview Menu (`MSCR_DISPLAY_SYS`)
- **Emergency & Mariner Tools:** NVS-persisted **Man Overboard (MOB)** (`PREV + NEXT` hold `1.5s`), HDOP-compensated **Anchor Drift Watch**, **16-Slot Waypoint Manager**, **256-Point CSV Track Recorder**, **Trip Computer**, **Nearest Safe Harbour Assistant**, and **16-Rule Hardware SafetyGate**.

---

## Hardware Configuration & Pin Map (`firmware/`)

| Module | Signal / Pin | ESP32 GPIO (DOIT DEVKIT V1) | Notes |
|--------|--------------|----------------------------:|-------|
| **2.8" ST7789 SPI TFT (`240×320`)** | `SDI (MOSI)` | `GPIO 23` | Shared VSPI data out (`3.3V` power & `LED`) |
| | `SDO (MISO)` | `GPIO 19` | Shared VSPI data in |
| | `SCK` | `GPIO 18` | Shared VSPI clock |
| | `CS` | `GPIO 15` | Display chip select (`SpiBusGuard` protected) |
| | `DC` | `GPIO 2` | Data / Command |
| | `RESET` | `GPIO 4` | Hardware reset |
| **SD Card Slot (Optional FAT32)** | `SD_CS` | `GPIO 5` | Shares `MOSI=23`, `MISO=19`, `SCK=18` @ `4 MHz` |
| **u-blox NEO-6M GPS (`GY-GPS6MV2`)** | `GPS TX → ESP32 RX2` | `GPIO 16` | `UART2` @ `9600 bps` |
| | `GPS RX ← ESP32 TX2` | `GPIO 17` | `UART2` @ `9600 bps` |
| **SmartElex MLX90393 Magnetometer** | `SDA` | `GPIO 21` | `I2C` 3-axis digital compass (`3.3V`) |
| | `SCL` | `GPIO 22` | `I2C` clock |
| **4 Physical Tactile Buttons** | `PREV` (`◀`) | `GPIO 32` | `INPUT_PULLUP` (Active `LOW` to `GND`) |
| | `NEXT` (`▶`) | `GPIO 33` | `INPUT_PULLUP` (`PREV+NEXT 1.5s` = **MOB**) |
| | `LOCK` (`●`) | `GPIO 25` | Lock/Select (`2.5s` hold = Compass Cal) |
| | `PAGE` (`☰`) | `GPIO 26` | Next View (`2×` = Theme · `3.0s` = Wi-Fi Sync) |

### Building & Flashing the ESP32 Firmware (PlatformIO)

```bash
cd firmware

# Optional: configure Harbour Wi-Fi credentials & backend URL
cp include/secrets.example.h include/secrets.h   # or edit src/config.h local overrides

# Build both portrait v2 chartplotter and classic landscape targets
pio run -e esp32_chartplotter_v2 -e esp32_garmin_classic

# Flash to connected ESP32 DevKit V1 (e.g. COM3 on Windows / /dev/ttyUSB0 on Linux)
pio run -e esp32_chartplotter_v2 -t upload --upload-port COM3
pio device monitor -b 115200
```

---

## Repository Structure

```text
Matsya_AI/
├── frontend/                   # React 19 + Vite + TypeScript + Leaflet PWA & public website
│   ├── src/
│   │   ├── pages/              # HomePage, Overview, MarineMap, Safety, Weather, Districts, Community
│   │   ├── expedition/         # Offline Expedition Mode (Plan, Download, HUD, Catch Log, Sync)
│   │   ├── map/                # Leaflet layers (97 Phase 4 cells, PFZ, GEBCO, SST, Chl-a, MPA)
│   │   ├── website/            # Animated marine hero & interactive visual components
│   │   └── i18n/               # English + Marathi dictionaries
│   └── package.json
│
├── backend/                    # Python FastAPI + PostgreSQL/PostGIS REST API
│   ├── app/
│   │   ├── api/v1/             # health, map, pfz, predictions, marine_bundle, expedition, community
│   │   ├── ml/                 # Calibrated Phase 4 SpatioOcean inference & SafetyGate
│   │   ├── models/ & schemas/  # SQLAlchemy/GeoAlchemy2 ORM & Pydantic contracts
│   │   └── services/           # Ingestion workers, provenance & freshness tracking
│   ├── static/offline/         # Prebuilt GEBCO contours, MUR SST, VIIRS Chl-a, currents & MPA GeoJSON
│   └── tests/                  # Pytest verification suite (marine_bundle, Phase 4, provenance)
│
├── firmware/                   # ESP32 PlatformIO C++ Marine Chartplotter Firmware
│   ├── src/
│   │   ├── main.cpp            # Non-blocking sensor/UI loop & 4-button gesture controller
│   │   ├── ui_chartplotter_v2.*# 240×320 ST7789 Garmin-inspired 2-strip sprite renderer (9 screens)
│   │   ├── nav_engine.*        # NEO-6M GPS + MLX90393 hard/soft-iron compass + geodesy
│   │   ├── safety_gate.*       # 16-rule independent embedded SafetyGate & ring-buffer log
│   │   ├── marine_features.*   # NVS MOB, Anchor Watch, 16 Waypoints, CSV Track, Trip, 9 Harbours
│   │   ├── data_sync.*         # Core-0 TLS /api/v1/marine_bundle sync + 97-cell embedded fallback
│   │   └── settings_store.*    # NVS persistent settings & schema migration
│   └── platformio.ini          # esp32_chartplotter_v2 & esp32_garmin_classic targets
│
├── ml/                         # Model training, feature engineering, Platt calibration & leakage audits
├── data_pipeline/              # Oceanography & official advisory acquisition pipelines
├── data/snapshots/             # Verified offline JSON snapshots for zero-DB local development
├── scripts/                    # Local Node dev API server & local HTTPS certificate tooling
├── tools/                      # Diagnostics probes & technical PDF documentation builder
├── docs/                       # Architecture, science specs, hardware guides & engineering reports
├── docker/ & docker-compose.yml
└── README.md
```

---

## Quick Start (Web Platform & Backend)

### Option A — Docker Compose (Full Stack + PostGIS)

```bash
git clone https://github.com/Abhishelar1928/Matsya_AI.git
cd Matsya_AI
cp .env.example .env

docker compose up --build -d

# Run database migrations on first boot
docker compose exec backend sh -c "cd /app/backend && PYTHONPATH=/app alembic upgrade head"
docker compose restart ingestion
```

| Service | Port | URL |
|---------|-----:|-----|
| **Frontend** (React + Vite) | `5173` | `http://localhost:5173` *(or `https://localhost:5173` if dev certs exist)* |
| **Backend** (FastAPI + Swagger) | `8000` | `http://localhost:8000/docs` |
| **Hardware Bundle Endpoint** | `8000` | `http://localhost:8000/api/v1/marine_bundle` |
| **PostgreSQL + PostGIS** | `5432` | `postgresql://matsya:matsya_dev@localhost:5432/matsya_ai` |

### Option B — Local Development Without Docker

**1. Start Backend (FastAPI):**
```bash
pip install -r backend/requirements.txt
uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000
```
*(Or run the zero-dependency snapshot server: `node scripts/dev-server/local_api_server.js`)*

**2. Start Frontend:**
```bash
cd frontend
npm install
npm run dev
```

**3. Run Backend & ML Verification Tests:**
```bash
pytest backend/tests/test_marine_bundle_api.py backend/tests/test_phase4_integration.py backend/tests/test_prediction_provenance.py -v
```

### Testing Offline Expedition PWA on a Phone (HTTPS)

Mobile browsers require **HTTPS** for live Geolocation and Service Worker caching:
1. Run `bash scripts/dev-https/generate-dev-certs.sh` to create a local CA + certificate in `frontend/certs/`.
2. Connect your phone to the same Wi-Fi network as your laptop.
3. Open `https://<YOUR-PC-IP>:5173/dev-ca.crt` on the phone to install the local dev CA certificate once, then launch `https://<YOUR-PC-IP>:5173/#expedition`.

---

## Project Status

| Track | Milestone / Deliverable | Status |
|-------|-------------------------|--------|
| **Data & PostGIS** | Maharashtra `0.25°` coastal grid, 9 landing centres, GEBCO bathymetry & Malvan MPA | ✅ Complete |
| **Oceanography** | MUR SST, VIIRS Chl-*a*, CMEMS currents, Open-Meteo Marine & INCOIS PFZ pipelines | ✅ Complete |
| **Phase 4 ML** | 5-year GFW v3 + 30 arc-sec bathymetry SpatioOcean model, Dual Platt calibration & leakage audit | ✅ Complete |
| **SafetyGate** | Deterministic weather, advisory, coastline & MPA safety engine with freshness enforcement | ✅ Complete |
| **Web & PWA** | Bilingual (`EN`/`MR`) Marine Map, Offline Expedition PWA, Catch Sync & Community Network | ✅ Complete |
| **Hardware Sync** | `/api/v1/marine_bundle` compact schema-validated endpoint for embedded devices | ✅ Complete |
| **ESP32 Firmware** | Milestones 0–10: 240×320 ST7789 Garmin-style UI, GPS/Compass Nav, MOB, Anchor, Sync & Diags | ✅ Complete |

---

## Data Integrity & Safety Disclaimer

- **No Fabricated Live Data:** MatsyaAI never fabricates live meteorological, oceanographic, or sensor measurements. Cached, fallback, or offline snapshots are explicitly badged with their provenance and timestamp, and unconnected expansion buses are clearly marked `NOT CONNECTED`.
- **Navigational Aid Only:** Model predictions estimate historical and environmental habitat suitability—they do not guarantee fish catches. Vector coastlines and GEBCO bathymetry contours are decision-support aids and **not** official hydrographic navigational charts; mariners must always obey official IMD / INCOIS / Coast Guard advisories.
