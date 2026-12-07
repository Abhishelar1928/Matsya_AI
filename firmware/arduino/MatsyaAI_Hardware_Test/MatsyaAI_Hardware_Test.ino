/*
 * MatsyaAI — Hardware Component Diagnostic Test (Arduino IDE)
 * ============================================================
 * Target Board : DOIT ESP32 DEVKIT V1 (30-Pin, 3.3V Logic)
 * Display      : 2.8" SPI TFT 240x320 (ST7789 Driver)
 * Compass      : SmartElex MLX90393 3-Axis Magnetometer (I2C)
 * GPS          : u-blox NEO-6M GY-GPS6MV2 (UART2 @ 9600 bps)
 * MicroSD      : NOT required (SD_CS is held HIGH to protect VSPI bus)
 *
 * REQUIRED ARDUINO IDE LIBRARIES (Sketch -> Include Library -> Manage Libraries):
 *   1. Adafruit GFX Library
 *   2. Adafruit ST7735 and ST7789 Library
 *   3. Adafruit MLX90393
 *   4. TinyGPSPlus (by Mikal Hart)
 *
 * PIN CONNECTIONS:
 *   TFT VCC    -> 3V3 (+) rail      | TFT GND    -> GND (-) rail
 *   TFT LED    -> 3V3 (+) rail      | TFT CS     -> GPIO 15
 *   TFT RESET  -> GPIO 4            | TFT DC     -> GPIO 2
 *   TFT MOSI   -> GPIO 23           | TFT SCK    -> GPIO 18
 *   TFT MISO   -> GPIO 19 (optional)| SD_CS      -> GPIO 5 (or leave NC)
 *   GPS VCC    -> 3V3 (+) rail      | GPS GND    -> GND (-) rail
 *   GPS TX     -> RX2 (GPIO 16)     | GPS RX     -> TX2 (GPIO 17)
 *   MLX 3.3V   -> 3V3 (+) rail      | MLX GND    -> GND (-) rail
 *   MLX SDA    -> GPIO 21           | MLX SCL    -> GPIO 22
 *   BTN PREV   -> GPIO 32 (+ GND)   | BTN NEXT   -> GPIO 33 (+ GND)
 *   BTN LOCK   -> GPIO 25 (+ GND)   | BTN PAGE   -> GPIO 26 (+ GND)
 */

#include <Arduino.h>
#include <SPI.h>
#include <Wire.h>
#include <WiFi.h>
#include <Adafruit_GFX.h>
#include <Adafruit_ST7789.h>
#include <Adafruit_MLX90393.h>
#include <TinyGPSPlus.h>
#include <cmath>
#include <cstdio>

// ---------------- Display Configuration ----------------
#define PIN_TFT_MOSI 23
#define PIN_TFT_MISO 19
#define PIN_TFT_SCK  18
#define PIN_TFT_CS   15
#define PIN_TFT_DC   2
#define PIN_TFT_RST  4
#define PIN_SD_CS    5

// If colors look inverted (cyan instead of red, white instead of black), set to true:
#define TFT_INVERT_COLORS false

// ---------------- GPS (UART2) ----------------
#define PIN_GPS_RX   16   // ESP32 RX2 <- GPS TX
#define PIN_GPS_TX   17   // ESP32 TX2 -> GPS RX
#define GPS_BAUD     9600

// ---------------- Compass (I2C) ----------------
#define PIN_I2C_SDA  21
#define PIN_I2C_SCL  22

// ---------------- 4 Tactile Push Buttons (Wire each to GPIO & GND) ----------------
#define PIN_BTN_PREV 32
#define PIN_BTN_NEXT 33
#define PIN_BTN_LOCK 25
#define PIN_BTN_PAGE 26

// Custom color palette (RGB565)
static constexpr uint16_t C_NAVY   = 0x08A4;  // Deep ocean navy background
static constexpr uint16_t C_PANEL  = 0x1149;  // Card fill
static constexpr uint16_t C_BORDER = 0x2B95;  // Subtle cyan-blue border
static constexpr uint16_t C_CYAN   = 0x3E7D;  // Matsya accent cyan
static constexpr uint16_t C_WHITE  = ST77XX_WHITE;
static constexpr uint16_t C_MUTED  = 0x9CF3;
static constexpr uint16_t C_GREEN  = 0x2FE4;
static constexpr uint16_t C_AMBER  = 0xFD20;
static constexpr uint16_t C_RED    = 0xF986;

Adafruit_ST7789 tft = Adafruit_ST7789(&SPI, PIN_TFT_CS, PIN_TFT_DC, PIN_TFT_RST);
Adafruit_MLX90393 mlx = Adafruit_MLX90393();
TinyGPSPlus gps;

bool     gMlxFound    = false;
uint8_t  gMlxAddr     = 0x00;
float    gMagX = 0.0f, gMagY = 0.0f, gMagZ = 0.0f;
float    gHeadingDeg  = 0.0f;
uint32_t gLastUiMs    = 0;
uint32_t gLastLogMs   = 0;
uint8_t  gI2cCount    = 0;

static const char* cardinal8(float deg) {
  static const char* const dirs[8] = {"N ", "NE", "E ", "SE", "S ", "SW", "W ", "NW"};
  float w = std::fmod(deg, 360.0f);
  if (w < 0.0f) w += 360.0f;
  return dirs[((int)((w + 22.5f) / 45.0f)) & 7];
}

static bool probeAndInitMlx90393() {
  static const uint8_t kAddrs[] = {0x0C, 0x0D, 0x0E, 0x0F, 0x18, 0x19, 0x1A, 0x1B};

  Serial.println("[I2C] Scanning bus (SDA=21, SCL=22)...");
  gI2cCount = 0;
  for (uint8_t addr = 0x03; addr <= 0x77; ++addr) {
    Wire.beginTransmission(addr);
    if (Wire.endTransmission() == 0) {
      Serial.printf("  - Found I2C device at 0x%02X\n", addr);
      gI2cCount++;
    }
  }
  if (gI2cCount == 0) {
    Serial.println("  - No I2C devices found! Check MLX90393 3.3V, GND, SDA(21), SCL(22).");
  }

  for (uint8_t addr : kAddrs) {
    Wire.beginTransmission(addr);
    if (Wire.endTransmission() == 0) {
      if (mlx.begin_I2C(addr, &Wire)) {
        gMlxAddr = addr;
        mlx.setGain(MLX90393_GAIN_1X);
        mlx.setResolution(MLX90393_X, MLX90393_RES_17);
        mlx.setResolution(MLX90393_Y, MLX90393_RES_17);
        mlx.setResolution(MLX90393_Z, MLX90393_RES_17);
        mlx.setOversampling(MLX90393_OSR_3);
        mlx.setFilter(MLX90393_FILTER_5);
        Serial.printf("[MLX90393] Initialized at 0x%02X\n", addr);
        return true;
      }
    }
  }
  return false;
}

static void drawStaticDashboard() {
  tft.fillScreen(C_NAVY);

  // Header
  tft.fillRect(0, 0, 240, 32, C_PANEL);
  tft.drawFastHLine(0, 32, 240, C_CYAN);
  tft.setTextSize(2);
  tft.setTextColor(C_WHITE, C_PANEL);
  tft.setCursor(10, 8);
  tft.print("MATSYA HARDWARE");

  // Card 1: TFT + ESP32 Status
  tft.fillRoundRect(6, 38, 228, 38, 4, C_PANEL);
  tft.drawRoundRect(6, 38, 228, 38, 4, C_BORDER);
  tft.setTextSize(1);
  tft.setTextColor(C_CYAN, C_PANEL);
  tft.setCursor(14, 44);
  tft.print("1. ESP32 + ST7789 240x320 TFT");

  // Card 2: MLX90393 Compass
  tft.fillRoundRect(6, 82, 228, 74, 4, C_PANEL);
  tft.drawRoundRect(6, 82, 228, 74, 4, C_BORDER);
  tft.setTextColor(C_CYAN, C_PANEL);
  tft.setCursor(14, 88);
  tft.print("2. MLX90393 COMPASS (I2C 21/22)");

  // Card 3: NEO-6M GPS
  tft.fillRoundRect(6, 162, 228, 86, 4, C_PANEL);
  tft.drawRoundRect(6, 162, 228, 86, 4, C_BORDER);
  tft.setTextColor(C_CYAN, C_PANEL);
  tft.setCursor(14, 168);
  tft.print("3. NEO-6M GPS (RX2=16 TX2=17)");

  // Card 4: 4 Buttons
  tft.fillRoundRect(6, 254, 228, 60, 4, C_PANEL);
  tft.drawRoundRect(6, 254, 228, 60, 4, C_BORDER);
  tft.setTextColor(C_CYAN, C_PANEL);
  tft.setCursor(14, 260);
  tft.print("4. BUTTONS (PRESS TO LIGHT UP)");
}

static void drawButtonPill(int x, int y, const char* label, bool pressed) {
  uint16_t fill = pressed ? C_GREEN : C_NAVY;
  uint16_t fg   = pressed ? C_NAVY  : C_WHITE;
  tft.fillRoundRect(x, y, 50, 30, 4, fill);
  tft.drawRoundRect(x, y, 50, 30, 4, pressed ? C_WHITE : C_BORDER);
  tft.setTextSize(1);
  tft.setTextColor(fg, fill);
  tft.setCursor(x + 7, y + 6);
  tft.print(label);
  tft.setCursor(x + 7, y + 17);
  tft.print(pressed ? "DOWN" : "UP  ");
}

static void refreshDashboard() {
  char line[42];

  // --- Card 1: Uptime ---
  tft.setTextSize(1);
  tft.setTextColor(C_GREEN, C_PANEL);
  std::snprintf(line, sizeof(line), "STATUS: OK   UP: %5lus   SD: OFF ",
                static_cast<unsigned long>(millis() / 1000UL));
  tft.setCursor(14, 59);
  tft.print(line);

  // --- Card 2: MLX90393 ---
  tft.setCursor(14, 103);
  if (gMlxFound) {
    tft.setTextColor(C_GREEN, C_PANEL);
    std::snprintf(line, sizeof(line), "LINK: OK (0x%02X)  I2C DEV: %u      ", gMlxAddr, gI2cCount);
    tft.print(line);

    tft.setTextColor(C_WHITE, C_PANEL);
    std::snprintf(line, sizeof(line), "X:%6.1f Y:%6.1f Z:%6.1f uT", gMagX, gMagY, gMagZ);
    tft.setCursor(14, 118);
    tft.print(line);

    tft.setTextColor(C_AMBER, C_PANEL);
    std::snprintf(line, sizeof(line), "RAW HDG: %3.0f deg (%s)         ", gHeadingDeg, cardinal8(gHeadingDeg));
    tft.setCursor(14, 134);
    tft.print(line);
  } else {
    tft.setTextColor(C_RED, C_PANEL);
    std::snprintf(line, sizeof(line), "LINK: NOT FOUND (I2C=%u)        ", gI2cCount);
    tft.print(line);
    tft.setTextColor(C_MUTED, C_PANEL);
    tft.setCursor(14, 118);
    tft.print("Check MLX 3V3, GND, SDA21, SCL22");
    tft.setCursor(14, 134);
    tft.print("Also check breadboard +/- rail  ");
  }

  // --- Card 3: NEO-6M GPS ---
  const uint32_t chars = gps.charsProcessed();
  const bool     hasFix = gps.location.isValid() && gps.location.age() < 5000UL;
  tft.setCursor(14, 183);
  if (chars < 15 && millis() > 4000UL) {
    tft.setTextColor(C_RED, C_PANEL);
    tft.print("UART2: NO DATA (Check TX->16)   ");
    tft.setTextColor(C_MUTED, C_PANEL);
    tft.setCursor(14, 199);
    tft.print("GPS TX -> ESP RX2 | RX -> TX2   ");
    tft.setCursor(14, 214);
    tft.print("Ensure GPS VCC=3V3 & GND shared ");
    tft.setCursor(14, 229);
    std::snprintf(line, sizeof(line), "BYTES RX: %-6lu                ", static_cast<unsigned long>(chars));
    tft.print(line);
  } else if (!hasFix) {
    tft.setTextColor(C_AMBER, C_PANEL);
    std::snprintf(line, sizeof(line), "NMEA OK (%lu B) - SEARCHING SATS", static_cast<unsigned long>(chars));
    tft.print(line);
    tft.setTextColor(C_WHITE, C_PANEL);
    tft.setCursor(14, 199);
    std::snprintf(line, sizeof(line), "SATS IN VIEW: %-2u  FIX: NO       ",
                  gps.satellites.isValid() ? gps.satellites.value() : 0);
    tft.print(line);
    tft.setTextColor(C_MUTED, C_PANEL);
    tft.setCursor(14, 214);
    tft.print("Put flat antenna facing sky/win ");
    tft.setCursor(14, 229);
    std::snprintf(line, sizeof(line), "FAILED CHK: %-4lu                ",
                  static_cast<unsigned long>(gps.failedChecksum()));
    tft.print(line);
  } else {
    tft.setTextColor(C_GREEN, C_PANEL);
    std::snprintf(line, sizeof(line), "FIX: 3D LOCK  SATS: %-2u HDOP:%.1f ",
                  gps.satellites.value(), gps.hdop.isValid() ? gps.hdop.hdop() : 99.9);
    tft.print(line);
    tft.setTextColor(C_WHITE, C_PANEL);
    tft.setCursor(14, 199);
    std::snprintf(line, sizeof(line), "LAT: %9.5f N                ", gps.location.lat());
    tft.print(line);
    tft.setCursor(14, 214);
    std::snprintf(line, sizeof(line), "LON: %9.5f E                ", gps.location.lng());
    tft.print(line);
    tft.setCursor(14, 229);
    std::snprintf(line, sizeof(line), "SOG: %4.1f kt   COG: %3.0f deg      ",
                  gps.speed.isValid() ? gps.speed.knots() : 0.0,
                  gps.course.isValid() ? gps.course.deg() : 0.0);
    tft.print(line);
  }

  // --- Card 4: 4 Tactile Buttons ---
  drawButtonPill(12,  275, "PRV32", digitalRead(PIN_BTN_PREV) == LOW);
  drawButtonPill(67,  275, "NXT33", digitalRead(PIN_BTN_NEXT) == LOW);
  drawButtonPill(122, 275, "LCK25", digitalRead(PIN_BTN_LOCK) == LOW);
  drawButtonPill(177, 275, "PAG26", digitalRead(PIN_BTN_PAGE) == LOW);
}

void setup() {
  Serial.begin(115200);
  delay(200);
  Serial.println("\n=== MatsyaAI Hardware Component Diagnostic ===");

  // Keep radios off to reduce power/noise during bench test
  WiFi.disconnect(true, true);
  WiFi.mode(WIFI_OFF);

  // Deselect unused SD header CS before starting TFT on shared VSPI bus
  pinMode(PIN_SD_CS, OUTPUT);
  digitalWrite(PIN_SD_CS, HIGH);

  pinMode(PIN_BTN_PREV, INPUT_PULLUP);
  pinMode(PIN_BTN_NEXT, INPUT_PULLUP);
  pinMode(PIN_BTN_LOCK, INPUT_PULLUP);
  pinMode(PIN_BTN_PAGE, INPUT_PULLUP);

  // Initialize ST7789 240x320 SPI Display
  SPI.begin(PIN_TFT_SCK, PIN_TFT_MISO, PIN_TFT_MOSI, PIN_TFT_CS);
  tft.init(240, 320);
  tft.setSPISpeed(27000000);
  tft.setRotation(0);
  tft.invertDisplay(TFT_INVERT_COLORS);
  tft.setTextWrap(false);

  // Brief RGB color test on boot
  tft.fillScreen(ST77XX_RED);   delay(200);
  tft.fillScreen(ST77XX_GREEN); delay(200);
  tft.fillScreen(ST77XX_BLUE);  delay(200);

  // Initialize I2C & MLX90393 Magnetometer
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  Wire.setClock(100000);
  gMlxFound = probeAndInitMlx90393();

  // Initialize UART2 for NEO-6M GPS
  Serial2.begin(GPS_BAUD, SERIAL_8N1, PIN_GPS_RX, PIN_GPS_TX);
  Serial.printf("[GPS] Serial2 listening @ %d bps (RX2=%d, TX2=%d)\n",
                GPS_BAUD, PIN_GPS_RX, PIN_GPS_TX);

  drawStaticDashboard();
  refreshDashboard();
}

void loop() {
  while (Serial2.available() > 0) {
    gps.encode(static_cast<char>(Serial2.read()));
  }

  const uint32_t now = millis();
  if ((now - gLastUiMs) >= 180UL) {
    gLastUiMs = now;
    if (gMlxFound && mlx.readData(&gMagX, &gMagY, &gMagZ)) {
      float hdg = std::atan2(gMagY, gMagX) * (180.0f / 3.14159265f);
      if (hdg < 0.0f) hdg += 360.0f;
      gHeadingDeg = hdg;
    }
    refreshDashboard();
  }

  if ((now - gLastLogMs) >= 1000UL) {
    gLastLogMs = now;
    Serial.printf("[DIAG] MLX=%s(%.1f,%.1f,%.1f hdg=%.0f) | GPS chars=%lu sats=%u fix=%d | BTNs=%d%d%d%d\n",
                  gMlxFound ? "OK" : "NO",
                  gMagX, gMagY, gMagZ, gHeadingDeg,
                  static_cast<unsigned long>(gps.charsProcessed()),
                  gps.satellites.isValid() ? gps.satellites.value() : 0,
                  gps.location.isValid() ? 1 : 0,
                  digitalRead(PIN_BTN_PREV) == LOW,
                  digitalRead(PIN_BTN_NEXT) == LOW,
                  digitalRead(PIN_BTN_LOCK) == LOW,
                  digitalRead(PIN_BTN_PAGE) == LOW);
  }

  delay(5);
}
