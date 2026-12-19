# 17. DOIT ESP32 DEVKIT V1 Marine Chartplotter — Hardware & Firmware Specification

> **Firmware Root:** `firmware/`  
> **Target MCU:** DOIT ESP32 DEVKIT V1 (`ESP32-D0WD-V3`, revision `v3.1`, Dual-Core `240 MHz`, `320 KB` RAM, `4 MB` Flash)  
> **Build System:** PlatformIO (`espressif32@^6.9.0`, Arduino framework `3.20017.241212`)  
> **Partition Table:** `huge_app.csv` (`3,145,728 B` app partition — reduced flash pressure from `92.7%` under `default.csv` to `40.1%`)

---

## 17.1 Verified Hardware Bill of Materials & 3.3V Pin Map

Every peripheral operates strictly on **3.3V logic** (`3V3` breadboard `+` rail, **never** `VIN` `5V`). Shared `VSPI` access between the TFT display and optional SD card slot is guarded by a FreeRTOS recursive mutex (`SpiBusGuard`).

| Subsystem | Module / Model | Signal | ESP32 Label | GPIO | Notes |
|---|---|---|---|---:|---|
| **Power** | Shared breadboard rails | `3V3` / `GND` | `3V3` / `GND` | — | Check continuous rail splits on breadboard |
| **Display** | 2.8" `240×320` ST7789 SPI TFT | `SDI (MOSI)` | `D23` | `23` | Shared VSPI MOSI (`27 MHz` TFT write clock) |
| | | `SDO (MISO)` | `D19` | `19` | Shared VSPI MISO (`16 MHz` read clock) |
| | | `SCK` | `D18` | `18` | Shared VSPI clock |
| | | `CS` | `D15` | `15` | Active LOW (boot-strapping pin) |
| | | `DC` | `D2` | `2` | Active data/command (hold `BOOT` if upload stalls) |
| | | `RESET` | `D4` | `4` | Hardware reset |
| | | `VCC` / `LED` | `3V3` rail | — | Logic power + backlight |
| **Storage** | Optional FAT32 SD slot (`<=32GB`) | `SD_CS` | `D5` | `5` | `4 MHz` conservative SPI clock; offline fallback if absent |
| **GNSS** | u-blox NEO-6M `GY-GPS6MV2` | `TX` → ESP32 | `RX2` | `16` | Hardware `UART2` @ `9600 bps` (U.FL patch antenna facing sky) |
| | | `RX` ← ESP32 | `TX2` | `17` | Hardware `UART2` TX |
| **Compass** | SmartElex `MLX90393` (3-axis) | `SDA` | `D21` | `21` | Hardware `I2C` (`0x0C..0x1B` auto-probed) |
| | | `SCL` | `D22` | `22` | Hard-iron NVS cal + `-0.5°` Maharashtra declination |
| **Controls** | 4 Tactile Push Buttons | `PREV` | `D32` | `32` | `INPUT_PULLUP`, Active LOW to GND |
| | | `NEXT` | `D33` | `33` | `INPUT_PULLUP`, Active LOW to GND |
| | | `LOCK` | `D25` | `25` | `INPUT_PULLUP`, Active LOW to GND |
| | | `PAGE` | `D26` | `26` | `INPUT_PULLUP`, Active LOW to GND |

> **Touchscreen Pins (`T_CLK`, `T_CS`, `T_DIN`, `T_DO`, `T_IRQ`):** Intentionally left disconnected (`-DTOUCH_CS=-1`); all operation uses the 4 rugged wet-hand tactile buttons.  
> **MicroSD Physical Adapter Note:** Displays fitted with full-size SD cages require an inexpensive passive **microSD-to-SD adapter** for an 8 GB FAT32 microSD card.

---

## 17.2 Firmware Architecture & Dual-Target PlatformIO Setup

```mermaid
flowchart TD
    subgraph Core1["ESP32 Core 1 — Real-Time UI & Sensors"]
        M["main.cpp (Loop & 4-Btn Debouncer)"]
        N["NavEngine (NEO-6M UART2 + MLX90393 I2C)"]
        S["SafetyGateManager (16 Rules + Coast/MPA)"]
        F["MarineFeaturesManager (MOB, Anchor, WPT, Track, Trip)"]
        ST["MarineRuntimeStore (97 Cells, 32 PFZ, SD Tiles)"]
        UI["MatsyaChartplotterUI (2-Strip 240x160 RGB565)"]
        M --> N
        M --> S
        M --> F
        M --> ST
        M --> UI
    end
    subgraph Shared["Shared Bus & Persistence"]
        SPI["SpiBusGuard (Recursive Mutex: TFT CS=15 / SD CS=5)"]
        NVS["ESP32 NVS (matsya_cfg, matsya_mlx, matsya_mob, matsya_wpt)"]
    end
    subgraph Core0["ESP32 Core 0 — Async Network Worker"]
        SYNC["DataSyncManager (WiFiClientSecure + Schema v2.0)"]
    end
    UI --> SPI
    F --> SPI
    SYNC --> SPI
    M --> NVS
    SYNC -->|"Atomic /marine_data.tmp -> /marine_data.json"| SD["FAT32 SD Card"]
    SYNC -->|"Unconditional WIFI_OFF"| RADIO["Wi-Fi / BT Power Off"]
```

### Complete Firmware Module Inventory (`firmware/src/`)

| File | Key Types / Symbols | Purpose |
|---|---|---|
| `platformio.ini` | `esp32_chartplotter_v2`, `esp32_garmin_classic` | Dual build targets, pinned libs (`TFT_eSPI`, `TinyGPSPlus`, `Adafruit MLX90393`, `ArduinoJson`), `-DMATSYA_TFT_INVERT=0` |
| `src/config.h` | `GpsFix`, `CompassState`, `SeaConditions`, `MarineBundle`, `DistrictCondition`, `SpiBusGuard` | Pin map, `FIRMWARE_VERSION "2.1.0"`, `BUNDLE_SCHEMA_VERSION "2.0"`, button timings, `secrets.h` include |
| `src/settings_store.h/.cpp` | `MarineSettings`, `SettingsStore` (`matsya_cfg`, `kCfgSchemaVer = 2`) | NVS persistence for theme (defaults to Dark Mode `1` with migration), units, 8 map layers, declination, sync credentials, thresholds |
| `src/marine_store.h/.cpp` | `MarineRuntimeStore gMarineStore` | Mutable 97-cell + 32-PFZ store, 7 filter/sort modes, `recommendBestZone()`, row-by-row SD raster tile loader (`/tiles/maha_z<z>.rgb565`) |
| `src/nav_engine.h/.cpp` | `NavMath`, `NavEngine` | Haversine distance, true bearing, drift crab angle, ETA, UTC+IST clocks, altitude, `ageMs`, HDOP degradation, 2-sample jump glitch filter (`>250m / <=2.5s`), NVS figure-8 calibration |
| `src/safety_gate.h/.cpp` | `SafetyGateManager gSafetyGate` | Independent 16-code rule engine (`SG_INFO`/`SG_WARNING`/`SG_CRITICAL`), 16-vertex Maharashtra coast polyline, 4 protected/shallow zones, 16-entry ring buffer history |
| `src/marine_features.h/.cpp` | `MarineFeaturesManager gMarineFeatures` | NVS-persisted MOB, HDOP-margin Anchor Watch, 16-slot Waypoints (NVS + `/waypoints.csv`), 256-pt Track Recorder (`/tracks/trip_latest.csv`), Trip Computer |
| `src/data_sync.h/.cpp` | `DataSyncManager` | MicroSD loader, honest offline fallback (no fabricated weather), Core 0 FreeRTOS async TLS sync, verified atomic SD write, exponential backoff |
| `src/ext_interfaces.h` | `ExtHardwareDescriptor` | Future optional bus descriptors (`Depth Sounder`, `AIS Receiver`, `Barometer`, `Alarm Buzzer`), explicitly reporting `NOT CONNECTED` |
| `src/ui_chartplotter_v2.h/.cpp` | `MatsyaChartplotterUI` | 9-screen `240×320` portrait chartplotter UI, 5 modal overlays, persistent Safety Banner, `DAY`/`NIGHT`/`RED` palettes, 51-vertex nautical chart, animated Home hero |
| `src/ui_garmin.h/.cpp` | `GarminUI` | Classic 3-page landscape (`320×240`) HUD target |
| `src/phase4_grid_data.h` | `kPhase4Cells[97]`, `kLandingCentres[9]`, `kPfzSamples[18]` | Embedded offline dataset compiled straight into flash |
| `src/main.cpp` | `setup()`, `loop()` | Single entrypoint powering both targets via `#if MATSYA_USE_CHARTPLOTTER_V2` |
| `tests/test_nav_math_host.cpp` | Host test suite | Geodesy & drift triangle verification |

### Memory Budget & Verified Dual-Target Build Metrics

- **2-Strip Rendering Buffer:** Instead of allocating a `153.6 KB` full-screen RGB565 framebuffer, `MatsyaChartplotterUI` allocates one reusable `240 × 160` RGB565 `TFT_eSprite` (`76.8 KB` heap) pushed in two passes (`oy = 0`, `oy = 160`).
- **C++11 Compiler Discipline:** `framework-arduinoespressif32 @ 3.20017.241212` builds with `-std=gnu++11`; all firmware structs avoid aggregate brace-init on types with default member initializers.

| Environment | Status | Static RAM Used | Flash Used (`huge_app.csv`) |
|---|---|---:|---:|
| **`esp32_chartplotter_v2`** (default) | **SUCCESS** | **`67,992 B` (`20.7%` of `327,680 B`)** | **`1,262,905 B` (`40.1%` of `3,145,728 B`)** |
| **`esp32_garmin_classic`** | **SUCCESS** | **`68,128 B` (`20.8%` of `327,680 B`)** | **`1,216,225 B` (`38.7%` of `3,145,728 B`)** |

---

## 17.3 Nine Primary Screens & Five Modal Overlays

### Primary Screens (`PAGE` GPIO 26 cycles)
1. **`MSCR_HOME` (Boot Default):** Mirrors `frontend/src/pages/HomePage.tsx` — deep Arabian Sea `#061624` banded backdrop, animated sinusoidal wave contours, 5 swimming fish silhouettes with wagging tails, rising bubbles, geometric MatsyaAI badge, centered **`MATSYA`** (white) + **`AI`** (`#49B8D5` cyan) wordmark, **`ENTER PLATFORM >`** button, and honest live hardware readiness bar (`GPS`/`MAG`/`SD` + `97 Cells | 18 PFZ`).
2. **`MSCR_OVERVIEW`:** SafetyGate callout card (independent of ML), 2×2 dynamic KPIs (`HIGH CELLS`, `INCOIS PFZ`, `WAVE HT`, `DATA STATE`), and 5 coastal district rows (`Palghar`, `Mumbai`, `Raigad`, `Ratnagiri`, `Sindhudurg`).
3. **`MSCR_MARINE_CHART`:** Realistic **Garmin Dark Mode** nautical chart featuring a **51-vertex Maharashtra coastline**, 6 coastal island markers (`Elephanta`, `Khanderi`, `Janjira`, `Suvarnadurg`, `Sindhudurg`, `Vengurla Rocks`), inland Sahyadri ridge line, graduated `100/50/20/10 m` shaded depth bands, `ARABIAN SEA` watermark, dotted `N`/`E` graticule, coastal town labels, see-through hatched high-activity cells (never hiding the sea), INCOIS PFZ dots, 9 landing centres, 256-pt breadcrumb track, 16 waypoints, Anchor Watch ring, pulsing red MOB rescue marker, directional boat chevron, North arrow & legend (auto-shifting down to `y=43` below any active Safety Banner), 3 zoom levels (`15.40–20.25°N, 70.75–74.45°E` on Zoom 0), Pan Mode, and Return-to-Boat.
4. **`MSCR_HOTSPOTS`:** All 97 ranked cells with 7 filter/sort modes (`ALL`, `HIGH`, `<=5KM`, `<=10KM`, `<=25KM`, `HAB`, `NEAR`) and Fishing Decision Assistant card explaining selection rationale + non-catch disclaimer.
5. **`MSCR_COMPASS_NAV`:** Large True/Mag heading readout, `SAT`/`HDOP`/`IST`/`UTC` strip, rotating compass rose, boat chevron, current-compensated steering vector (real `MarineBundle` current only), `kt`/`km/h` toggle, 250 m arrival toast, and target routing priority (**1. MOB → 2. Active Waypoint → 3. Selected PFZ Cell**).
6. **`MSCR_SEA_CONDITIONS`:** Threshold-driven summary banner + 6 cards (SST & Front, Ocean Current, Wave Height/Period, Wind Speed/Dir, Tide & Sun IST, Window & Advisory). Honestly labels absent feeds `UNAVAILABLE` / `STALE`.
7. **`MSCR_HARBOUR_SYNC`:** Core-0 FreeRTOS background Wi-Fi/TLS sync progress bar, schema `v2.0` status, bytes received, source provenance, and guaranteed `WIFI_OFF` battery shutdown.
8. **`MSCR_COMPASS_CAL`:** 10-second figure-8 MLX90393 calibration showing live progress bar and raw X/Y/Z magnetometer counts saved to NVS (`matsya_mlx`).
9. **`MSCR_DISPLAY_SYS`:** Scrollable **20-item** menu (8 map layers, Display Theme, Distance/Speed units, NVS Magnetic Declination `-2.0..+1.0°`, Auto Harbour Sync, Wave Alert limit, 4 overlay launchers, isolated QA `Fault Preview`, and emergency `Trigger MOB`).

### Five Modal Overlays
- **`MOVL_SAFETY`:** Active SafetyGate rules, distance to coast, acknowledge highest (`LOCK`) / all (`LONG NEXT`), and 16-entry ring buffer history.
- **`MOVL_MOB`:** Emergency Man Overboard beacon (`PREV+NEXT >= 1.5s`), NVS-persisted coordinates, UTC timestamp, live rescue range/bearing/steer cue.
- **`MOVL_ANCHOR`:** Arms at valid GPS fix only, HDOP safety margin (`4..25 m`), `+/- 10m` radius adjustment, drift progress meter, raises `SGC_ANCHOR_DRAG` (`SG_CRITICAL`).
- **`MOVL_MARINE_TOOLS`:** 3 tabs — **Waypoints** (16 NVS+SD slots), **Trip Computer** (distance, moving/total time, max/avg SOG, `N/256` track points, `/tracks/trip_latest.csv`), and **Harbours** (9 Maharashtra landing centres with nearest badge).
- **`MOVL_DIAGNOSTICS`:** Page `1/2 SYS` (FW/schema, GNSS chars/HDOP, MLX90393 addr/cal/raw XYZ, SD/Wi-Fi, sync counts/last error, `FreeHeap`/`MinFreeHeap`, sketch/free flash, uptime) and Page `2/2 EXT` (all 4 `NOT CONNECTED` external expansion buses + verified GPIO pin map).

---

## 17.4 Independent `SafetyGate` Rule Matrix (16 Alert Codes)

| Code | Rule | Severity | Trigger / Detail |
|---:|---|---|---|
| `1` | `SGC_GPS_LOST` | `WARNING` | No live GPS fix |
| `2` | `SGC_GPS_STALE` | `WARNING` | Fix age `> 5,000 ms` |
| `3` | `SGC_HDOP_DEGRADED` | `WARNING` | HDOP exceeds configured `maxHdopWarn` (`3.5`) |
| `4` | `SGC_GPS_JUMP` | `INFO` | 2-sample glitch filter rejected `> 250 m / <= 2.5 s` jump |
| `5` | `SGC_HIGH_WAVE` | `WARN`/`CRIT` | Wave `>= maxWaveM` (`CRIT` at `+0.7 m`) |
| `6` | `SGC_HIGH_WIND` | `WARN`/`CRIT` | Wind `>= maxWindKnots` (`CRIT` at `+8 kt`) |
| `7` | `SGC_OFFICIAL_WARN` | `WARN`/`CRIT` | Authoritative advisory (`SEVERE`/`CYCLONE` → `CRIT`) |
| `8` | `SGC_LOW_VISIBILITY` | `WARNING` | Reserved visibility rule |
| `9` | `SGC_SHORE_PROX` | `WARN`/`CRIT` | `< 300 m` from coast polyline (`< 150 m` → `CRIT`) |
| `10` | `SGC_MPA_ZONE` | `WARNING` | Inside Malvan, Thane Flamingo, Vengurla Rocks, or Angria Reef |
| `11` | `SGC_TARGET_ON_SHORE` | `WARNING` | Active target east of / `< 150 m` from coastline |
| `12` | `SGC_COMPASS_FAULT` | `WARN`/`INFO` | MLX90393 missing (`WARN`) or uncalibrated (`INFO`) |
| `13` | `SGC_SD_ABSENT` | `INFO` | MicroSD unmounted; running embedded offline mode |
| `14` | `SGC_SYNC_STALE` | `INFO` | Sync failure or stale fallback bundle |
| `15` | `SGC_MOB_ACTIVE` | `CRITICAL` | Man Overboard beacon active |
| `16` | `SGC_ANCHOR_DRAG` | `CRITICAL` | Anchor drift exceeds `radiusM + hdopMarginM` |

---

## 17.5 Four-Button Control Matrix

| Button | Short Press | Long Press | Special Combo / Double-Tap |
|---|---|---|---|
| **`PREV` (GPIO 32)** | Previous item / cell / up / map | `0.9s`: Return-to-Boat, Safety Alerts, Delete WPT | **`PREV + NEXT` (`>=1.5s`)**: Emergency **MOB** |
| **`NEXT` (GPIO 33)** | Next item / cell / down | `0.9s`: Pan mode, Filter cycle, Tools, Anchor, Ack All | **`PREV + NEXT` (`>=1.5s`)**: Emergency **MOB** |
| **`LOCK` (GPIO 25)** | Enter / Lock / Toggle / Arm / Ack | `2.5s`: **MLX90393 Compass Calibration** | — |
| **`PAGE` (GPIO 26)** | Next screen / Close overlay | `3.0s`: **Harbour Wi-Fi Sync** | **Double-tap (`<380ms`)**: Cycle `DAY` / `NIGHT` / `RED` |

---

## 17.6 Verified Physical Hardware Upload (`COM3`)
- **Device Detected:** `Silicon Labs CP210x USB to UART Bridge (COM3)`, `ESP32-D0WD-V3 (revision v3.1)`, MAC `00:70:07:17:a1:d8`
- **Latest Flashed Binary:** `esp32_chartplotter_v2` (`1,269,488 B` written @ `921600` baud, `749.7 kbit/s`, `Hash of data verified`, RTS hard reset).
- **Milestones Completed:** `0` through `10` plus Dark Mode nautical map overhaul and animated `MATSYA AI` boot Home Page (`firmware/MILESTONES.md`, `firmware/README.md`).
