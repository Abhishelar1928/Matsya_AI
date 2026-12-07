

/*
 * MatsyaAI — Standalone Marine Chartplotter & Fishing Hotspot Navigator
 * =====================================================================
 * Adapted for Arduino IDE 2 and your connected hardware:
 *   - Board   : DOIT ESP32 DEVKIT V1 (30-Pin, 3.3V Logic)
 *   - Display : 2.8" SPI TFT 240x320 (ST7789 Driver)
 *   - Compass : SmartElex MLX90393 3-Axis Magnetometer (I2C 21/22)
 *   - GPS     : u-blox NEO-6M GY-GPS6MV2 (UART2 RX2=16 / TX2=17 @ 9600 bps)
 *   - Storage : Built-in 6 Maharashtra Coastal Zones (NO SD card required yet)
 *
 * REQUIRED ARDUINO IDE LIBRARIES (Sketch -> Include Library -> Manage Libraries):
 *   1. Adafruit GFX Library
 *   2. Adafruit ST7735 and ST7789 Library
 *   3. Adafruit MLX90393
 *   4. TinyGPSPlus (by Mikal Hart)
 *
 * CONTROLS (4 Tactile Buttons wired between GPIO and GND):
 *   - PREV (GPIO 32) : Previous fishing zone (when unlocked)
 *   - NEXT (GPIO 33) : Next fishing zone (when unlocked)
 *   - LOCK (GPIO 25) : Short press = Lock / Unlock target | Hold 2.5s = 10s Compass Calibration
 *   - PAGE (GPIO 26) : Short press = Switch page (NAV / RADAR / SEA INTEL) | Double press = Day/Night Theme
 */

#include <Arduino.h>
#include <Preferences.h>
#include <SPI.h>
#include <Wire.h>
#include <WiFi.h>
#include <Adafruit_GFX.h>
#include <Adafruit_ST7789.h>
#include <Adafruit_MLX90393.h>
#include <TinyGPSPlus.h>
#include <cmath>
#include <cstdio>

// ---------------- Pinout Configuration ----------------
#define PIN_TFT_MOSI 23
#define PIN_TFT_MISO 19
#define PIN_TFT_SCK  18
#define PIN_TFT_CS   15
#define PIN_TFT_DC   2
#define PIN_TFT_RST  4
#define PIN_SD_CS    5

#define TFT_INVERT_COLORS false  // Set true if colors look inverted on your module

#define PIN_GPS_RX   16   // ESP32 RX2 <- NEO-6M TX
#define PIN_GPS_TX   17   // ESP32 TX2 -> NEO-6M RX
#define GPS_BAUD     9600

#define PIN_I2C_SDA  21
#define PIN_I2C_SCL  22

#define PIN_BTN_PREV 32
#define PIN_BTN_NEXT 33
#define PIN_BTN_LOCK 25
#define PIN_BTN_PAGE 26

// ---------------- Maharashtra Constants ----------------
static constexpr float    MAG_DECLINATION_DEG     = -0.5f;   // West Coast declination
static constexpr int16_t  IST_OFFSET_MINUTES      = 330;     // UTC+05:30
static constexpr float    DEFAULT_CRUISE_KNOTS    = 6.0f;
static constexpr float    KNOTS_TO_KMH            = 1.852f;
static constexpr uint32_t COMPASS_CAL_DURATION_MS = 10000UL;
static constexpr double   EARTH_RADIUS_M          = 6371000.0;
static constexpr double   DEG_TO_RAD_D            = 3.14159265358979323846 / 180.0;
static constexpr double   RAD_TO_DEG_D            = 180.0 / 3.14159265358979323846;

static constexpr uint32_t BTN_DEBOUNCE_MS         = 35UL;
static constexpr uint32_t BTN_DOUBLE_CLICK_MS     = 380UL;
static constexpr uint32_t BTN_SHORT_MAX_MS        = 1500UL;
static constexpr uint32_t BTN_LONG_CAL_MS         = 2500UL;

// ---------------- Data Models ----------------
struct Spot {
  const char* id;
  const char* name;
  const char* species;
  double      latitude;
  double      longitude;
  uint8_t     confidencePct;
  float       sstC;
  bool        thermalFront;
  float       depthM;
  float       currentKnots;
  float       currentDirDeg;
  const char* currentCard;
};

static const Spot kMaharashtraSpots[] = {
  {"Z01", "Alibaug Outer Shelf", "POMFRET",  18.625, 72.625, 92, 28.6f, true,  38.0f, 1.4f, 225.0f, "SW"},
  {"Z02", "Mumbai Prongs Bank",  "BOMBIL",   18.875, 72.675, 86, 28.4f, false, 24.0f, 1.2f, 215.0f, "SW"},
  {"Z03", "Murud Janjira Drop",  "SEERFISH", 18.275, 72.650, 84, 28.7f, true,  44.0f, 1.5f, 230.0f, "SW"},
  {"Z04", "Ratnagiri Bank W",    "MACKEREL", 16.950, 72.875, 91, 28.9f, true,  62.0f, 1.3f, 210.0f, "SW"},
  {"Z05", "Harnai Shelf Edge",   "TUNA",     17.750, 72.625, 76, 28.5f, false, 78.0f, 1.6f, 235.0f, "SW"},
  {"Z06", "Malvan Reef North",   "SNAPPER",  16.125, 73.125, 88, 29.0f, true,  48.0f, 1.1f, 200.0f, "S"},
};
static constexpr size_t kSpotCount = sizeof(kMaharashtraSpots) / sizeof(kMaharashtraSpots[0]);

struct GpsState {
  bool     valid        = false;
  double   latitude     = 18.8950;  // Mumbai/Alibaug indoor fallback reference
  double   longitude    = 72.7650;
  float    sogKnots     = 0.0f;
  float    cogDeg       = 0.0f;
  uint8_t  satellites   = 0;
  float    hdop         = 99.9f;
  uint8_t  hourIst      = 6;
  uint8_t  minuteIst    = 0;
  bool     timeValid    = false;
  uint32_t lastFixMs    = 0;
};

struct CompassState {
  bool    sensorReady     = false;
  bool    calibrated      = false;
  bool    calibrating     = false;
  uint8_t calProgressPct  = 0;
  float   magneticHeading = 0.0f;
  float   trueHeading     = 0.0f;
  float   rawX = 0.0f, rawY = 0.0f, rawZ = 0.0f;
};

struct NavSolution {
  float distanceMeters          = 0.0f;
  float trueBearingDeg          = 0.0f;
  float relativeSteeringDeg     = 0.0f;
  float driftCompHeadingDeg     = 0.0f;
  float driftCompSteerDeg       = 0.0f;
  float crabAngleDeg            = 0.0f;
  float etaMinutes              = -1.0f;
};

enum UiPage : uint8_t {
  PAGE_COMPASS_NAV = 0,
  PAGE_RADAR_PLOT  = 1,
  PAGE_CONDITIONS  = 2,
  PAGE_COUNT       = 3,
};

enum ThemeMode : uint8_t {
  THEME_DAY   = 0,
  THEME_NIGHT = 1,
};

struct Palette {
  uint16_t bg;
  uint16_t header;
  uint16_t card;
  uint16_t border;
  uint16_t text;
  uint16_t muted;
  uint16_t accent;
  uint16_t target;
  uint16_t warn;
  uint16_t ok;
  uint16_t bad;
};

static constexpr Palette kDayPalette = {
  0xF7DF,  // Soft marine white-blue bg (#F2F8FC)
  0x13B7,  // Matsya primary blue header (#1976B9)
  0xFFFF,  // White card
  0xCE7C,  // Subtle border (#E2EAF0)
  0x1189,  // Deep navy heading (#17324D)
  0x63AC,  // Slate muted
  0x13B7,  // Primary blue accent
  0xF944,  // Vivid target orange-red
  0xE460,  // Amber
  0x1568,  // Sea green
  0xD000,  // Alert red
};

static constexpr Palette kNightPalette = {
  0x0000,  // True black marine night bg
  0x1800,  // Dark red header
  0x1000,  // Very dark red card
  0x5000,  // Dim red border
  0xF800,  // Night-vision red primary text
  0xB000,  // Muted red
  0xFA60,  // Warm red-amber accent
  0xFFE0,  // Bright yellow target pip
  0xFC00,  // Orange-amber
  0x0540,  // Dim green status
  0xF800,  // Red
};

// ---------------- Math Helpers ----------------
static float wrap360(float deg) {
  float r = std::fmod(deg, 360.0f);
  if (r < 0.0f) r += 360.0f;
  return (r >= 359.9999f) ? 0.0f : r;
}

static float wrap180(float deg) {
  float r = wrap360(deg);
  if (r > 180.0f) r -= 360.0f;
  return r;
}

static const char* cardinal8(float deg) {
  static const char* const kDirs[8] = {"N ", "NE", "E ", "SE", "S ", "SW", "W ", "NW"};
  return kDirs[static_cast<int>((wrap360(deg) + 22.5f) / 45.0f) & 7];
}

static void formatDist(float meters, char* out, size_t len) {
  if (meters < 1000.0f) {
    std::snprintf(out, len, "%4.0fm", meters);
  } else if (meters < 10000.0f) {
    std::snprintf(out, len, "%4.1fkm", meters * 0.001f);
  } else {
    std::snprintf(out, len, "%4.0fkm", meters * 0.001f);
  }
}

static double haversineM(double lat1, double lon1, double lat2, double lon2) {
  const double dLat = (lat2 - lat1) * DEG_TO_RAD_D;
  const double dLon = (lon2 - lon1) * DEG_TO_RAD_D;
  const double a1 = lat1 * DEG_TO_RAD_D;
  const double a2 = lat2 * DEG_TO_RAD_D;
  const double s1 = std::sin(dLat * 0.5);
  const double s2 = std::sin(dLon * 0.5);
  double a = s1 * s1 + std::cos(a1) * std::cos(a2) * s2 * s2;
  a = (a < 0.0) ? 0.0 : ((a > 1.0) ? 1.0 : a);
  return EARTH_RADIUS_M * 2.0 * std::atan2(std::sqrt(a), std::sqrt(1.0 - a));
}

static float bearingDeg(double lat1, double lon1, double lat2, double lon2) {
  const double p1 = lat1 * DEG_TO_RAD_D;
  const double p2 = lat2 * DEG_TO_RAD_D;
  const double dl = (lon2 - lon1) * DEG_TO_RAD_D;
  const double y = std::sin(dl) * std::cos(p2);
  const double x = std::cos(p1) * std::sin(p2) - std::sin(p1) * std::cos(p2) * std::cos(dl);
  return wrap360(static_cast<float>(std::atan2(y, x) * RAD_TO_DEG_D));
}

static NavSolution solveNavigation(const GpsState& gps, const CompassState& cmp, const Spot& s) {
  NavSolution nav;
  nav.distanceMeters = static_cast<float>(haversineM(gps.latitude, gps.longitude, s.latitude, s.longitude));
  nav.trueBearingDeg = bearingDeg(gps.latitude, gps.longitude, s.latitude, s.longitude);
  nav.relativeSteeringDeg = wrap180(nav.trueBearingDeg - cmp.trueHeading);

  const float boatSpd = (gps.sogKnots >= 1.5f) ? gps.sogKnots : DEFAULT_CRUISE_KNOTS;
  if (s.currentKnots > 0.05f && boatSpd > 0.2f) {
    const float diffRad = wrap180(s.currentDirDeg - nav.trueBearingDeg) * static_cast<float>(DEG_TO_RAD_D);
    float sinCrab = -(s.currentKnots / boatSpd) * std::sin(diffRad);
    if (sinCrab > 0.94f) sinCrab = 0.94f;
    if (sinCrab < -0.94f) sinCrab = -0.94f;
    nav.crabAngleDeg = std::asin(sinCrab) * static_cast<float>(RAD_TO_DEG_D);
  }
  nav.driftCompHeadingDeg = wrap360(nav.trueBearingDeg + nav.crabAngleDeg);
  nav.driftCompSteerDeg   = wrap180(nav.driftCompHeadingDeg - cmp.trueHeading);

  if (gps.sogKnots >= 0.3f) {
    nav.etaMinutes = ((nav.distanceMeters * 0.001f) / (gps.sogKnots * KNOTS_TO_KMH)) * 60.0f;
  }
  return nav;
}

// ---------------- Button Debouncer ----------------
struct DebouncedBtn {
  uint8_t  pin;
  bool     stablePressed    = false;
  bool     lastRawPressed   = false;
  uint32_t lastDebounceMs   = 0;
  uint32_t pressStartMs     = 0;
  bool     longFired        = false;
  uint32_t lastShortUpMs    = 0;
  bool     pendingSingleTap = false;

  void begin() {
    pinMode(pin, INPUT_PULLUP);
    const bool p = (digitalRead(pin) == LOW);
    stablePressed = lastRawPressed = p;
    lastDebounceMs = millis();
  }
};

struct BtnEvent {
  bool shortPress  = false;
  bool doublePress = false;
  bool longHold    = false;
};

static BtnEvent pollBtn(DebouncedBtn& b, bool allowDouble, uint32_t longMs) {
  BtnEvent ev;
  const uint32_t now = millis();
  const bool raw = (digitalRead(b.pin) == LOW);
  if (raw != b.lastRawPressed) {
    b.lastRawPressed = raw;
    b.lastDebounceMs = now;
  }
  if ((now - b.lastDebounceMs) >= BTN_DEBOUNCE_MS) {
    if (raw != b.stablePressed) {
      b.stablePressed = raw;
      if (b.stablePressed) {
        b.pressStartMs = now;
        b.longFired    = false;
      } else {
        const uint32_t held = now - b.pressStartMs;
        if (!b.longFired && held < BTN_SHORT_MAX_MS) {
          if (allowDouble) {
            if (b.pendingSingleTap && (now - b.lastShortUpMs) <= BTN_DOUBLE_CLICK_MS) {
              b.pendingSingleTap = false;
              ev.doublePress = true;
            } else {
              b.pendingSingleTap = true;
              b.lastShortUpMs = now;
            }
          } else {
            ev.shortPress = true;
          }
        }
      }
    } else if (b.stablePressed && !b.longFired && (now - b.pressStartMs) >= longMs) {
      b.longFired = true;
      b.pendingSingleTap = false;
      ev.longHold = true;
    }
  }
  if (allowDouble && b.pendingSingleTap && !b.stablePressed && (now - b.lastShortUpMs) > BTN_DOUBLE_CLICK_MS) {
    b.pendingSingleTap = false;
    ev.shortPress = true;
  }
  return ev;
}

// ---------------- Globals ----------------
Adafruit_ST7789 tft = Adafruit_ST7789(&SPI, PIN_TFT_CS, PIN_TFT_DC, PIN_TFT_RST);
Adafruit_MLX90393 mlx = Adafruit_MLX90393();
TinyGPSPlus tinyGps;
Preferences prefs;

GpsState     gGps;
CompassState gCompass;
UiPage       gPage         = PAGE_COMPASS_NAV;
ThemeMode    gTheme        = THEME_DAY;
size_t       gSelectedSpot = 0;
bool         gLocked       = false;
bool         gNeedLayout   = true;
uint32_t     gLastDrawMs   = 0;

// MLX90393 hard-iron calibration bounds (uT) saved in ESP32 NVS
float gCalMinX = -45.0f, gCalMaxX = 45.0f;
float gCalMinY = -45.0f, gCalMaxY = 45.0f;
float gCalMinZ = -45.0f, gCalMaxZ = 45.0f;
uint32_t gCalStartMs   = 0;
uint32_t gLastMagMs    = 0;
bool     gFilterSeeded = false;
float    gSinAvg       = 0.0f;
float    gCosAvg       = 1.0f;

// Previous needle/radar/calibration state so updates stay flicker-free
float gPrevHdgNeedle   = -999.0f;
float gPrevTgtBug      = -999.0f;
float gPrevRadarHdg    = -999.0f;
bool  gCalStaticDrawn  = false;

DebouncedBtn gBtnPrev{PIN_BTN_PREV};
DebouncedBtn gBtnNext{PIN_BTN_NEXT};
DebouncedBtn gBtnLock{PIN_BTN_LOCK};
DebouncedBtn gBtnPage{PIN_BTN_PAGE};

static const Palette& activePalette() {
  return (gTheme == THEME_NIGHT) ? kNightPalette : kDayPalette;
}

// ---------------- Sensor Init & Calibration ----------------
static void loadCompassCal() {
  prefs.begin("matsya_mlx", true);
  if (prefs.getBool("valid", false)) {
    gCalMinX = prefs.getFloat("minX", -45.0f);
    gCalMaxX = prefs.getFloat("maxX", 45.0f);
    gCalMinY = prefs.getFloat("minY", -45.0f);
    gCalMaxY = prefs.getFloat("maxY", 45.0f);
    gCalMinZ = prefs.getFloat("minZ", -45.0f);
    gCalMaxZ = prefs.getFloat("maxZ", 45.0f);
    gCompass.calibrated = true;
  }
  prefs.end();
}

static void saveCompassCal() {
  prefs.begin("matsya_mlx", false);
  prefs.putBool("valid", true);
  prefs.putFloat("minX", gCalMinX); prefs.putFloat("maxX", gCalMaxX);
  prefs.putFloat("minY", gCalMinY); prefs.putFloat("maxY", gCalMaxY);
  prefs.putFloat("minZ", gCalMinZ); prefs.putFloat("maxZ", gCalMaxZ);
  prefs.end();
  gCompass.calibrated = true;
}

static void startCompassCalibration() {
  if (!gCompass.sensorReady) return;
  gCompass.calibrating = true;
  gCompass.calProgressPct = 0;
  gCalStartMs = millis();
  gCalMinX = gCalMinY = gCalMinZ =  1e6f;
  gCalMaxX = gCalMaxY = gCalMaxZ = -1e6f;
  gNeedLayout = true;
}

static bool initMlx90393() {
  static const uint8_t kAddrs[] = {0x0C, 0x0D, 0x0E, 0x0F, 0x18, 0x19, 0x1A, 0x1B};
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  Wire.setClock(100000);
  for (uint8_t addr : kAddrs) {
    Wire.beginTransmission(addr);
    if (Wire.endTransmission() == 0 && mlx.begin_I2C(addr, &Wire)) {
      mlx.setGain(MLX90393_GAIN_1X);
      mlx.setResolution(MLX90393_X, MLX90393_RES_17);
      mlx.setResolution(MLX90393_Y, MLX90393_RES_17);
      mlx.setResolution(MLX90393_Z, MLX90393_RES_17);
      mlx.setOversampling(MLX90393_OSR_3);
      mlx.setFilter(MLX90393_FILTER_5);
      Serial.printf("[MLX90393] Ready at 0x%02X\n", addr);
      return true;
    }
  }
  Serial.println("[MLX90393] Not detected on I2C (21/22)");
  return false;
}

static void updateGps() {
  while (Serial2.available() > 0) {
    tinyGps.encode(static_cast<char>(Serial2.read()));
  }
  if (tinyGps.location.isUpdated() && tinyGps.location.isValid()) {
    gGps.valid     = true;
    gGps.latitude  = tinyGps.location.lat();
    gGps.longitude = tinyGps.location.lng();
    gGps.lastFixMs = millis();
  } else if (gGps.valid && (millis() - gGps.lastFixMs) > 10000UL) {
    gGps.valid = false;
  }
  gGps.sogKnots   = tinyGps.speed.isValid() ? static_cast<float>(tinyGps.speed.knots()) : 0.0f;
  gGps.cogDeg     = tinyGps.course.isValid() ? static_cast<float>(tinyGps.course.deg()) : 0.0f;
  gGps.satellites = tinyGps.satellites.isValid() ? static_cast<uint8_t>(tinyGps.satellites.value()) : 0;
  gGps.hdop       = tinyGps.hdop.isValid() ? static_cast<float>(tinyGps.hdop.hdop()) : 99.9f;

  if (tinyGps.time.isValid()) {
    int mins = tinyGps.time.hour() * 60 + tinyGps.time.minute() + IST_OFFSET_MINUTES;
    mins = ((mins % 1440) + 1440) % 1440;
    gGps.hourIst   = static_cast<uint8_t>(mins / 60);
    gGps.minuteIst = static_cast<uint8_t>(mins % 60);
    gGps.timeValid = true;
  }
}

static void updateCompass() {
  if (!gCompass.sensorReady) return;
  const uint32_t now = millis();
  if ((now - gLastMagMs) < 35UL) return;
  gLastMagMs = now;

  float x = 0.0f, y = 0.0f, z = 0.0f;
  if (!mlx.readData(&x, &y, &z)) return;
  gCompass.rawX = x; gCompass.rawY = y; gCompass.rawZ = z;

  if (gCompass.calibrating) {
    if (x < gCalMinX) gCalMinX = x; if (x > gCalMaxX) gCalMaxX = x;
    if (y < gCalMinY) gCalMinY = y; if (y > gCalMaxY) gCalMaxY = y;
    if (z < gCalMinZ) gCalMinZ = z; if (z > gCalMaxZ) gCalMaxZ = z;
    const uint32_t elapsed = now - gCalStartMs;
    gCompass.calProgressPct = static_cast<uint8_t>((elapsed * 100UL) / COMPASS_CAL_DURATION_MS);
    if (elapsed >= COMPASS_CAL_DURATION_MS) {
      gCompass.calibrating = false;
      gCompass.calProgressPct = 100;
      if ((gCalMaxX - gCalMinX) > 4.0f && (gCalMaxY - gCalMinY) > 4.0f) {
        saveCompassCal();
      }
      gNeedLayout = true;
    }
    return;
  }

  float cx = x - 0.5f * (gCalMinX + gCalMaxX);
  float cy = y - 0.5f * (gCalMinY + gCalMaxY);
  const float sx = 0.5f * (gCalMaxX - gCalMinX);
  const float sy = 0.5f * (gCalMaxY - gCalMinY);
  if (sx > 2.0f && sy > 2.0f) {
    const float avg = 0.5f * (sx + sy);
    cx *= (avg / sx);
    cy *= (avg / sy);
  }

  float rawHdg = wrap360(static_cast<float>(std::atan2(cy, cx) * RAD_TO_DEG_D));
  const float rad = rawHdg * static_cast<float>(DEG_TO_RAD_D);
  if (!gFilterSeeded) {
    gFilterSeeded = true;
    gSinAvg = std::sin(rad);
    gCosAvg = std::cos(rad);
  } else {
    gSinAvg = 0.25f * std::sin(rad) + 0.75f * gSinAvg;
    gCosAvg = 0.25f * std::cos(rad) + 0.75f * gCosAvg;
  }
  gCompass.magneticHeading = wrap360(static_cast<float>(std::atan2(gSinAvg, gCosAvg) * RAD_TO_DEG_D));
  gCompass.trueHeading     = wrap360(gCompass.magneticHeading + MAG_DECLINATION_DEG);
}

// ---------------- UI Drawing ----------------
static void drawStatusHeader(const Palette& p) {
  tft.fillRect(0, 0, 240, 26, p.header);
  tft.drawFastHLine(0, 26, 240, p.border);
  tft.setTextSize(1);
  tft.setTextColor((gTheme == THEME_NIGHT) ? p.text : ST77XX_WHITE, p.header);
  tft.setCursor(8, 9);
  tft.print("MATSYA AI");
}

static void updateStatusTelemetry(const Palette& p) {
  char hdrRight[30];
  std::snprintf(hdrRight, sizeof(hdrRight), "%s SAT:%u %02u:%02u",
                gGps.valid ? "GPS " : "SIM ",
                gGps.satellites,
                gGps.hourIst,
                gGps.minuteIst);
  uint16_t statusCol = gGps.valid ? p.ok : p.warn;
  tft.setTextSize(1);
  tft.setTextColor(statusCol, p.header);
  tft.setCursor(116, 9);
  tft.print(hdrRight);
}

static void drawFooterHint(const Palette& p, const char* txt) {
  tft.fillRect(0, 300, 240, 20, p.header);
  tft.setTextSize(1);
  tft.setTextColor((gTheme == THEME_NIGHT) ? p.text : ST77XX_WHITE, p.header);
  tft.setCursor(6, 306);
  tft.print(txt);
}

static void drawLayoutPage1(const Palette& p) {
  tft.fillScreen(p.bg);
  drawStatusHeader(p);

  // Target selector banner
  tft.fillRoundRect(6, 32, 228, 42, 4, p.card);
  tft.drawRoundRect(6, 32, 228, 42, 4, gLocked ? p.target : p.border);

  // Compass dial static ring
  const int cx = 120, cy = 148, r = 64;
  tft.fillCircle(cx, cy, r + 4, p.card);
  tft.drawCircle(cx, cy, r, p.border);
  tft.drawCircle(cx, cy, r - 12, p.border);
  tft.setTextSize(1);
  tft.setTextColor(p.muted, p.card);
  tft.setCursor(cx - 2, cy - r + 4);  tft.print("N");
  tft.setCursor(cx - 2, cy + r - 11); tft.print("S");
  tft.setCursor(cx + r - 10, cy - 3); tft.print("E");
  tft.setCursor(cx - r + 5, cy - 3);  tft.print("W");
  gPrevHdgNeedle = -999.0f;
  gPrevTgtBug    = -999.0f;

  // Lower numeric telemetry card
  tft.fillRoundRect(6, 222, 228, 72, 4, p.card);
  tft.drawRoundRect(6, 222, 228, 72, 4, p.border);
  drawFooterHint(p, "PRV/NXT:Zone  LCK:Lock/Cal  PAG:View");
}

static void updatePage1(const Palette& p, const Spot& sp, const NavSolution& nav) {
  char line[40];

  // Top target banner
  tft.setTextSize(1);
  tft.setTextColor(gLocked ? p.target : p.accent, p.card);
  std::snprintf(line, sizeof(line), "%s %s %-18s",
                gLocked ? "[LOCK]" : "[ZONE]", sp.id, sp.name);
  tft.setCursor(12, 38);
  tft.print(line);

  tft.setTextColor(p.muted, p.card);
  std::snprintf(line, sizeof(line), "%-9s CONF:%2u%%  SST:%.1fC   ",
                sp.species, sp.confidencePct, sp.sstC);
  tft.setCursor(12, 54);
  tft.print(line);

  // Compass dial dynamic needle & target bug
  const int cx = 120, cy = 148, rNeedle = 44, rBug = 58;
  if (gPrevHdgNeedle > -500.0f) {
    float aOld = (gPrevHdgNeedle - 90.0f) * static_cast<float>(DEG_TO_RAD_D);
    tft.drawLine(cx, cy, cx + static_cast<int>(std::cos(aOld) * rNeedle),
                 cy + static_cast<int>(std::sin(aOld) * rNeedle), p.card);
    float bOld = (gPrevTgtBug - 90.0f) * static_cast<float>(DEG_TO_RAD_D);
    tft.fillCircle(cx + static_cast<int>(std::cos(bOld) * rBug),
                   cy + static_cast<int>(std::sin(bOld) * rBug), 4, p.card);
  }

  float aNew = (gCompass.trueHeading - 90.0f) * static_cast<float>(DEG_TO_RAD_D);
  tft.drawLine(cx, cy, cx + static_cast<int>(std::cos(aNew) * rNeedle),
               cy + static_cast<int>(std::sin(aNew) * rNeedle), p.accent);
  float bNew = (nav.driftCompHeadingDeg - 90.0f) * static_cast<float>(DEG_TO_RAD_D);
  tft.fillCircle(cx + static_cast<int>(std::cos(bNew) * rBug),
                 cy + static_cast<int>(std::sin(bNew) * rBug), 4, p.target);
  tft.fillCircle(cx, cy, 4, p.text);
  gPrevHdgNeedle = gCompass.trueHeading;
  gPrevTgtBug    = nav.driftCompHeadingDeg;

  // Heading center badge
  std::snprintf(line, sizeof(line), "%3.0f%c %s", gCompass.trueHeading, (char)247, cardinal8(gCompass.trueHeading));
  tft.setTextSize(1);
  tft.setTextColor(p.text, p.card);
  tft.setCursor(cx - 21, cy + 16);
  tft.print(line);

  // Lower numerical box
  char distStr[12];
  formatDist(nav.distanceMeters, distStr, sizeof(distStr));
  tft.setTextSize(2);
  tft.setTextColor(p.text, p.card);
  std::snprintf(line, sizeof(line), "STEER %+4.0f%c  %s",
                nav.driftCompSteerDeg, (char)247,
                (std::fabs(nav.driftCompSteerDeg) <= 5.0f) ? "ON " : (nav.driftCompSteerDeg > 0 ? "R->" : "<-L"));
  tft.setCursor(12, 230);
  tft.print(line);

  tft.setTextSize(1);
  tft.setTextColor(p.muted, p.card);
  std::snprintf(line, sizeof(line), "DIST:%s  BRG:%03.0f  DRIFT:%+4.1f ",
                distStr, nav.trueBearingDeg, nav.crabAngleDeg);
  tft.setCursor(12, 256);
  tft.print(line);

  if (nav.etaMinutes >= 0.0f) {
    std::snprintf(line, sizeof(line), "SOG:%4.1fkt  ETA:%4.0fmin  %s    ",
                  gGps.sogKnots, nav.etaMinutes, gCompass.sensorReady ? "MLX OK" : "NO MAG");
  } else {
    std::snprintf(line, sizeof(line), "SOG:%4.1fkt  ETA:--      %s    ",
                  gGps.sogKnots, gCompass.sensorReady ? "MLX OK" : "NO MAG");
  }
  tft.setCursor(12, 274);
  tft.print(line);
}

static void drawRadarGrid(const Palette& p) {
  const int cx = 120, cy = 154;
  tft.fillCircle(cx, cy, 100, p.bg);
  tft.drawCircle(cx, cy, 96, p.border);
  tft.drawCircle(cx, cy, 64, p.border);
  tft.drawCircle(cx, cy, 32, p.border);
  tft.drawFastHLine(24, cy, 192, p.border);
  tft.drawFastVLine(cx, 58, 192, p.border);
  tft.fillTriangle(cx, cy - 6, cx - 5, cy + 5, cx + 5, cy + 5, p.accent);
}

static void drawLayoutPage2(const Palette& p) {
  tft.fillScreen(p.bg);
  drawStatusHeader(p);
  drawRadarGrid(p);
  gPrevRadarHdg = -999.0f;
  drawFooterHint(p, "RADAR: HEAD-UP (50km RANGE)");
}

static void updatePage2(const Palette& p) {
  const int cx = 120, cy = 154;
  const float maxRangeM = 50000.0f;

  char hdr[36];
  std::snprintf(hdr, sizeof(hdr), "OFFSHORE RADAR  HDG %03.0f%c       ",
                gCompass.trueHeading, (char)247);
  tft.setTextSize(1);
  tft.setTextColor(p.text, p.bg);
  tft.setCursor(10, 34);
  tft.print(hdr);

  if (gPrevRadarHdg < -500.0f || std::fabs(wrap180(gCompass.trueHeading - gPrevRadarHdg)) >= 2.0f) {
    drawRadarGrid(p);
    gPrevRadarHdg = gCompass.trueHeading;
  }

  // Plot each spot relative to vessel heading (Head-Up)
  for (size_t i = 0; i < kSpotCount; ++i) {
    const float dM  = static_cast<float>(haversineM(gGps.latitude, gGps.longitude,
                                                    kMaharashtraSpots[i].latitude,
                                                    kMaharashtraSpots[i].longitude));
    const float brg = bearingDeg(gGps.latitude, gGps.longitude,
                                 kMaharashtraSpots[i].latitude,
                                 kMaharashtraSpots[i].longitude);
    const float rel = wrap180(brg - gCompass.trueHeading);
    const float frac = (dM > maxRangeM) ? 1.0f : (dM / maxRangeM);
    const float rad  = (rel - 90.0f) * static_cast<float>(DEG_TO_RAD_D);
    const int px = cx + static_cast<int>(std::cos(rad) * frac * 90.0f);
    const int py = cy + static_cast<int>(std::sin(rad) * frac * 90.0f);

    const bool sel = (i == gSelectedSpot);
    tft.fillCircle(px, py, sel ? 5 : 3, sel ? p.target : p.ok);
    tft.setTextColor(sel ? p.target : p.muted, p.bg);
    tft.setCursor(px + 6, py - 3);
    tft.print(kMaharashtraSpots[i].id);
  }

  char foot[38];
  const Spot& sp = kMaharashtraSpots[gSelectedSpot];
  std::snprintf(foot, sizeof(foot), "SEL:%s %-16s %2u%%",
                sp.id, sp.name, sp.confidencePct);
  tft.setTextColor(p.text, p.bg);
  tft.setCursor(10, 276);
  tft.print(foot);
}

static void drawLayoutPage3(const Palette& p) {
  tft.fillScreen(p.bg);
  drawStatusHeader(p);
  tft.fillRoundRect(8, 34, 224, 256, 4, p.card);
  tft.drawRoundRect(8, 34, 224, 256, 4, p.border);
  drawFooterHint(p, "PAGE:Next  DBL-PAGE:Day/Night");
}

static void updatePage3(const Palette& p, const Spot& sp, const NavSolution& nav) {
  char line[40];
  tft.setTextSize(1);

  tft.setTextColor(p.accent, p.card);
  std::snprintf(line, sizeof(line), "ZONE %s : %-20s", sp.id, sp.name);
  tft.setCursor(16, 44); tft.print(line);

  tft.setTextColor(p.text, p.card);
  std::snprintf(line, sizeof(line), "TARGET SPECIES : %-12s", sp.species);
  tft.setCursor(16, 66); tft.print(line);

  std::snprintf(line, sizeof(line), "ZONE SCORE     : %u%% (HIGH)    ", sp.confidencePct);
  tft.setCursor(16, 84); tft.print(line);

  std::snprintf(line, sizeof(line), "SEA TEMP (SST) : %.1f C %-8s", sp.sstC, sp.thermalFront ? "[FRONT]" : "");
  tft.setCursor(16, 102); tft.print(line);

  std::snprintf(line, sizeof(line), "OCEAN CURRENT  : %.1f kt %s (%03.0f)", sp.currentKnots, sp.currentCard, sp.currentDirDeg);
  tft.setCursor(16, 120); tft.print(line);

  std::snprintf(line, sizeof(line), "DEPTH CONTOUR  : %.0f m          ", sp.depthM);
  tft.setCursor(16, 138); tft.print(line);

  std::snprintf(line, sizeof(line), "SPOT COORDS    : %.3fN %.3fE ", sp.latitude, sp.longitude);
  tft.setCursor(16, 156); tft.print(line);

  tft.drawFastHLine(16, 174, 208, p.border);

  std::snprintf(line, sizeof(line), "BOAT GPS       : %s (%u sats)  ", gGps.valid ? "3D LOCK" : "INDOOR SIM", gGps.satellites);
  tft.setCursor(16, 184); tft.print(line);

  std::snprintf(line, sizeof(line), "BOAT LAT/LON   : %.4fN %.4fE", gGps.latitude, gGps.longitude);
  tft.setCursor(16, 202); tft.print(line);

  std::snprintf(line, sizeof(line), "MLX90393 HDG   : %03.0f TRUE (CAL:%s)", gCompass.trueHeading, gCompass.calibrated ? "Y" : "N");
  tft.setCursor(16, 220); tft.print(line);

  std::snprintf(line, sizeof(line), "TARGET BRG/CRAB: %03.0f / %+4.1f deg ", nav.trueBearingDeg, nav.crabAngleDeg);
  tft.setCursor(16, 238); tft.print(line);

  tft.setTextColor(p.muted, p.card);
  tft.setCursor(16, 264);
  tft.print("Hold LOCK 2.5s for Figure-8 Cal");
}

static void drawCalibrationOverlay(const Palette& p) {
  if (!gCalStaticDrawn) {
    tft.fillScreen(p.bg);
    drawStatusHeader(p);
    tft.fillRoundRect(16, 70, 208, 160, 6, p.card);
    tft.drawRoundRect(16, 70, 208, 160, 6, p.warn);

    tft.setTextSize(2);
    tft.setTextColor(p.warn, p.card);
    tft.setCursor(28, 86);
    tft.print("COMPASS CAL");

    tft.setTextSize(1);
    tft.setTextColor(p.text, p.card);
    tft.setCursor(28, 118); tft.print("Rotate unit smoothly in");
    tft.setCursor(28, 132); tft.print("a FIGURE-8 for 10 seconds.");

    drawFooterHint(p, "Press LOCK anytime to cancel");
    gCalStaticDrawn = true;
  }

  updateStatusTelemetry(p);
  char pct[24];
  std::snprintf(pct, sizeof(pct), "PROGRESS: %3u%%    ", gCompass.calProgressPct);
  tft.setTextSize(2);
  tft.setTextColor(p.accent, p.card);
  tft.setCursor(36, 168);
  tft.print(pct);
}

// ---------------- Arduino Setup & Loop ----------------
void setup() {
  Serial.begin(115200);
  delay(150);
  Serial.println("\n=== MatsyaAI Marine Navigator Boot ===");

  WiFi.disconnect(true, true);
  WiFi.mode(WIFI_OFF);

  pinMode(PIN_SD_CS, OUTPUT);
  digitalWrite(PIN_SD_CS, HIGH);

  gBtnPrev.begin();
  gBtnNext.begin();
  gBtnLock.begin();
  gBtnPage.begin();

  SPI.begin(PIN_TFT_SCK, PIN_TFT_MISO, PIN_TFT_MOSI, PIN_TFT_CS);
  tft.init(240, 320);
  tft.setSPISpeed(27000000);
  tft.setRotation(0);
  tft.invertDisplay(TFT_INVERT_COLORS);
  tft.setTextWrap(false);

  loadCompassCal();
  gCompass.sensorReady = initMlx90393();
  Serial2.begin(GPS_BAUD, SERIAL_8N1, PIN_GPS_RX, PIN_GPS_TX);
  gNeedLayout = true;
}

void loop() {
  updateGps();
  updateCompass();

  const BtnEvent evPrev = pollBtn(gBtnPrev, false, 60000UL);
  const BtnEvent evNext = pollBtn(gBtnNext, false, 60000UL);
  const BtnEvent evLock = pollBtn(gBtnLock, false, BTN_LONG_CAL_MS);
  const BtnEvent evPage = pollBtn(gBtnPage, true,  60000UL);

  bool forceDraw = false;

  if (gCompass.calibrating) {
    if (evLock.shortPress) {
      gCompass.calibrating = false;
      gNeedLayout = true;
      forceDraw   = true;
    }
  } else {
    if (evPrev.shortPress && !gLocked) {
      gSelectedSpot = (gSelectedSpot == 0) ? (kSpotCount - 1) : (gSelectedSpot - 1);
      if (gPage == PAGE_RADAR_PLOT) gNeedLayout = true;
      forceDraw = true;
    }
    if (evNext.shortPress && !gLocked) {
      gSelectedSpot = (gSelectedSpot + 1) % kSpotCount;
      if (gPage == PAGE_RADAR_PLOT) gNeedLayout = true;
      forceDraw = true;
    }
    if (evLock.shortPress) {
      gLocked   = !gLocked;
      gNeedLayout = true;
      forceDraw = true;
    }
    if (evLock.longHold) {
      startCompassCalibration();
      forceDraw = true;
    }
    if (evPage.shortPress) {
      gPage       = static_cast<UiPage>((static_cast<uint8_t>(gPage) + 1) % PAGE_COUNT);
      gNeedLayout = true;
      forceDraw   = true;
    }
    if (evPage.doublePress) {
      gTheme      = (gTheme == THEME_DAY) ? THEME_NIGHT : THEME_DAY;
      gNeedLayout = true;
      forceDraw   = true;
    }
  }

  const uint32_t now = millis();
  const uint32_t intervalMs = gCompass.calibrating ? 120UL : 160UL;
  if (forceDraw || gNeedLayout || (now - gLastDrawMs) >= intervalMs) {
    gLastDrawMs = now;
    const Palette& p = activePalette();

    if (gCompass.calibrating) {
      drawCalibrationOverlay(p);
      gNeedLayout = false;
    } else {
      gCalStaticDrawn = false;
      if (gNeedLayout) {
        if (gPage == PAGE_COMPASS_NAV)      drawLayoutPage1(p);
        else if (gPage == PAGE_RADAR_PLOT)  drawLayoutPage2(p);
        else                                drawLayoutPage3(p);
        gNeedLayout = false;
      }
      updateStatusTelemetry(p);
      const Spot& sp = kMaharashtraSpots[gSelectedSpot];
      const NavSolution nav = solveNavigation(gGps, gCompass, sp);
      if (gPage == PAGE_COMPASS_NAV)      updatePage1(p, sp, nav);
      else if (gPage == PAGE_RADAR_PLOT)  updatePage2(p);
      else                                updatePage3(p, sp, nav);
    }
  }

  delay(5);
}
