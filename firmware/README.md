# MatsyaAI Marine Chartplotter Firmware (DOIT ESP32 DEVKIT V1)

Offline-first marine chartplotter, safety monitor, and fishing-zone navigator for Maharashtra coastal waters, targeting the 30-pin **DOIT ESP32 DEVKIT V1 (`ESP32-D0WD-V3`)**.

---

## 1. Architecture Overview

```text
+-------------------------------------------------------------------+
|                        src/main.cpp                               |
|  Boot -> Wi-Fi/BT OFF -> NVS Settings -> SD & Sensors -> Loop     |
|  - Simultaneous PREV+NEXT (>=1.5s): Emergency MOB (NVS)           |
|  - Non-blocking FreeRTOS Sync Poll & Auto-Sync Backoff            |
+---------+----------------+-----------------+----------------------+
          |                |                 |
          v                v                 v
+-----------------+ +--------------+ +------------------------------+
| NavEngine       | | SafetyGate   | | MarineFeatures & Store       |
| (nav_engine)    | | (safety_gate)| | (marine_features/store)      |
| - NEO-6M UART2  | | - 16 Rules   | | - 97 Phase4 Cells, 32 PFZ    |
| - MLX90393 I2C  | | - Coast Dist | | - MOB (NVS), Anchor Watch    |
| - Jump Filter   | | - MPA Check  | | - 16 Waypoints (NVS + CSV)   |
| - IST/UTC/Decl  | | - 16-Hist RB | | - 256-pt Track + Trip Stats  |
+-----------------+ +--------------+ +------------------------------+
          \                |                 /
           v               v                v
+-------------------------------------------------------------------+
|      MatsyaChartplotterUI (ui_chartplotter_v2.h/.cpp)             |
|  2-Strip 240x160 RGB565 Sprite (~76.8 KB) behind SpiBusGuard      |
|  - 8 Primary Screens + 5 Overlays + Persistent Safety Banner      |
|  - DAY / NIGHT / RED Palettes + Isolated Fault QA Preview         |
+-------------------------------------------------------------------+
          |                                  |
          v                                  v
+-------------------------+        +--------------------------------+
| DataSync (data_sync)    |        | ext_interfaces.h               |
| - Core 0 Wi-Fi Task     |        | - Depth/AIS/Baro/Buzzer        |
| - TLS CA + Schema v2.0  |        |   marked NOT CONNECTED         |
| - Atomic SD Replace     |        +--------------------------------+
+-------------------------+
```

### Firmware Source Modules (`firmware/src/`)

| Module | Purpose |
|---|---|
| [`platformio.ini`](platformio.ini) | Dual PlatformIO environments (`esp32_chartplotter_v2`, `esp32_garmin_classic`), `huge_app.csv` (`3.0 MB` app partition), `ST7789_DRIVER` |
| [`src/main.cpp`](src/main.cpp) | Main application state machine, 4-button debounced gestures + `PREV+NEXT` MOB combo, NVS sync persistence, dual-target entrypoint |
| [`src/config.h`](src/config.h) | Pin definitions, telemetry structs (`GpsFix`, `CompassState`, `MarineBundle`, `SeaConditions`), and `SpiBusGuard` VSPI recursive mutex |
| [`src/settings_store.h`](src/settings_store.h) / [`src/settings_store.cpp`](src/settings_store.cpp) | ESP32 NVS (`matsya_cfg`) persistence for theme, units, 8 map layers, declination, sync URL/credentials, and weather thresholds |
| [`src/marine_store.h`](src/marine_store.h) / [`src/marine_store.cpp`](src/marine_store.cpp) | Mutable runtime store (97 Phase 4 cells, 32 PFZ points, 9 harbours), 7 fishing filters, recommendation scorer, row-by-row SD tile streamer |
| [`src/nav_engine.h`](src/nav_engine.h) / [`src/nav_engine.cpp`](src/nav_engine.cpp) | `NavMath` geodesy + NEO-6M UART2 + MLX90393 I2C fusion, NVS figure-8 calibration, declination, IST/UTC clocks, jump filter |
| [`src/safety_gate.h`](src/safety_gate.h) / [`src/safety_gate.cpp`](src/safety_gate.cpp) | Independent 16-code rule engine (`INFO`/`WARNING`/`CRITICAL`), Maharashtra coast/MPA checks, acknowledge & 16-entry history |
| [`src/marine_features.h`](src/marine_features.h) / [`src/marine_features.cpp`](src/marine_features.cpp) | NVS-persisted MOB, HDOP-margin Anchor Watch, 16-slot Waypoints, 256-pt Track Recorder (`/tracks/trip_latest.csv`), Trip Computer |
| [`src/data_sync.h`](src/data_sync.h) / [`src/data_sync.cpp`](src/data_sync.cpp) | MicroSD `/marine_data.json` loader + Core 0 FreeRTOS TLS/HTTP sync worker (`/api/v1/marine_bundle`) with atomic file replacement |
| [`src/ui_chartplotter_v2.h`](src/ui_chartplotter_v2.h) / [`src/ui_chartplotter_v2.cpp`](src/ui_chartplotter_v2.cpp) | 8-screen `240x320` portrait chartplotter UI, 5 modal overlays, persistent safety banner, and `DAY`/`NIGHT`/`RED` palettes |
| [`src/ext_interfaces.h`](src/ext_interfaces.h) | Hardware interface descriptors for unattached buses (`Depth Sounder`, `AIS Receiver`, `Barometer`, `Alarm Buzzer` -> `NOT CONNECTED`) |
| [`src/ui_garmin.h`](src/ui_garmin.h) / [`src/ui_garmin.cpp`](src/ui_garmin.cpp) | Classic 3-page landscape (`320x240`) HUD target (`esp32_garmin_classic`) |

---

## 2. Verified Hardware Wiring (3.3V Logic Only)

| Module | Signal | ESP32 Label / GPIO | Notes |
|---|---|---|---|
| **Power Rails** | `3V3` / `GND` | `3V3` / `GND` | Shared breadboard `+` (3.3V) and `-` (GND) rails |
| **2.8" ST7789 SPI TFT (240x320)** | `MOSI` / `MISO` / `SCK` | `D23` / `D19` / `D18` | Shared VSPI bus protected by `SpiBusGuard` |
| | `CS` / `DC` / `RESET` | `D15` / `D2` / `D4` | Hold `BOOT` or unplug `D2` if serial flash fails |
| **MicroSD (Optional FAT32)** | `SD_CS` | `D5` (**GPIO 5**) | Optional `4 MHz` SPI; firmware falls back offline cleanly |
| **u-blox NEO-6M GY-GPS6MV2** | `TX` -> ESP32 / `RX` <- ESP32 | `RX2` (`16`) / `TX2` (`17`) | Hardware `UART2` @ `9600 bps` |
| **SmartElex MLX90393** | `SDA` / `SCL` | `D21` / `D22` | Hardware `I2C` (`0x0C..0x1B` auto-probe) |
| **4 Tactile Switches** | `PREV` / `NEXT` / `LOCK` / `PAGE` | `D32` / `D33` / `D25` / `D26` | `INPUT_PULLUP` Active LOW |

---

## 3. Screens, Overlays & Physical Controls

### Primary Screens (`PAGE` short press cycles)
1. **Marine Map** (Default boot screen): Coastline vector + optional SD raster tile (`/tiles/maha_z<z>.rgb565`), 97 Phase 4 cells, 32 PFZ markers, 9 landing centres, 256-pt breadcrumb track, 16 waypoints, Anchor circle, MOB marker, North arrow, scale bar, pan/cell-select modes.
2. **Fishing Zones**: 7 filter/sort modes (`ALL`, `HIGH`, `<=5KM`, `<=10KM`, `<=25KM`, `HAB`, `NEAR`) + Decision Assistant recommendation card (explicitly notes activity probability is not guaranteed catch).
3. **Navigation**: Rotating compass rose, True/Mag heading, SAT/HDOP/IST/UTC strip, current drift crab vector, and priority target routing (**MOB -> Active Waypoint -> PFZ Cell**).
4. **Sea Conditions**: Threshold-driven marine summary + hourly/parameter cards; marks absent feeds honestly as `UNAVAILABLE` / `STALE`.
5. **Harbour Sync**: FreeRTOS background Wi-Fi/TLS sync progress, schema `v2.0` validation, atomic SD caching, and automatic `WIFI_OFF`.
6. **Calibration**: 10s figure-8 MLX90393 calibration saved to ESP32 NVS (`matsya_mlx`).
7. **Layers & Sys**: 20-item scrollable menu (8 map layers, theme, distance/speed units, mag declination, auto-sync, wave limit, overlay tools, QA fault preview, emergency MOB).
8. **Overview**: Independent SafetyGate callout banner, 2x2 dynamic KPIs, and 5 coastal district rows.

### Modal Overlays
- **SafetyGate (`MOVL_SAFETY`)**: Active safety alerts, coast proximity, acknowledge actions, and 16-entry history ring buffer (`LONG PREV` on Overview/Nav/Sea Conditions or Screen 8).
- **MOB Alert (`MOVL_MOB`)**: Triggered anywhere via **simultaneous `PREV + NEXT >= 1.5s`** (or Screen 8 item 20); NVS-persisted rescue range/bearing/steer.
- **Anchor Watch (`MOVL_ANCHOR`)**: Arms anchor circle at valid GPS fix with HDOP margin (`LONG NEXT` on Sea Conditions or Screen 8).
- **Marine Tools (`MOVL_MARINE_TOOLS`)**: Tabbed `Waypoints` (16 slots), `Trip Comp` (distance/timers/max-avg SOG/track log), and `Harbours` (`LONG NEXT` on Overview or Screen 8).
- **System Diagnostics (`MOVL_DIAGNOSTICS`)**: 2-page live sensor/heap/flash/sync status + honest `NOT CONNECTED` external hardware buses (`Depth Sounder`, `AIS Receiver`, `Barometer`, `Alarm Buzzer`).

### Button Mapping
- `PREV` / `NEXT`: Scroll / Prev-Next cell / Cursor up-down (Long `0.9s`: Context action — Center Boat, Pan Mode, Filter Mode, Open Safety/Tools/Anchor, Delete Waypoint).
- `LOCK`: Lock target / Toggle / Acknowledge / Arm (`Hold 2.5s`: Compass Calibration).
- `PAGE`: Next screen / Close overlay (`Double-tap`: Cycle `DAY` -> `NIGHT` -> `RED`; `Hold 3.0s`: Harbour Wi-Fi Sync).
- **`PREV + NEXT` (Simultaneous >= `1.5s`)**: Emergency Man Overboard (MOB).

---

## 4. Backend Sync Contract (`GET /api/v1/marine_bundle`)

FastAPI endpoint (`backend/app/api/v1/marine.py`) and local dev server (`scripts/dev-server/local_api_server.js`) serve `schema_version: "2.0"` JSON payloads consumed by `DataSync` (default target configurable via NVS `matsya_cfg` or `secrets.h`):
- `schema_version`, `generated_at`, `source`, `region`, `bundle_bytes`
- `conditions`: `safety_status`, `advisory_source`, `wave_height_m`, `wave_period_s`, `wind_speed_kts`, `wind_dir`, `sst_c`, `current_speed_kts`, `current_dir_deg`, `tide_state`, `optimal_window`, `sunrise_ist`, `sunset_ist`, `is_stale`, `districts[5]`
- `spots[]` (top fishing spots), `cells[]` (97 grid cells), `pfz_points[]` (INCOIS advisories)

---

## 5. Build & Upload in PlatformIO

```powershell
# Build both firmware environments
pio run -e esp32_chartplotter_v2 -e esp32_garmin_classic

# Upload default 8-screen Portrait ST7789 Chartplotter
pio run -e esp32_chartplotter_v2 -t upload --upload-port COM3
pio device monitor -b 115200
```

### Known Hardware Limitations
- Depth sounder, AIS receiver, barometer, and buzzer alarm hardware are **not connected** in the current bench build; Screen `System Diags` (`2/2 EXT`) reports each as `NOT CONNECTED`.
- Without a valid outdoor GNSS fix (`gps.valid == false`), Anchor Watch arming is refused and coast/MPA checks report `--` rather than inventing coordinates.
- If colours appear inverted on the ST7789 panel, toggle `-DMATSYA_TFT_INVERT=1` in [`platformio.ini`](platformio.ini).
