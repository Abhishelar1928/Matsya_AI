#include "ui_garmin.h"

#ifdef ARDUINO

#include "nav_engine.h"

#include <cmath>
#include <cstdio>
#include <cstring>

#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

namespace {
constexpr float kDegToRad = static_cast<float>(M_PI) / 180.0f;

// Marine bearing `degClockwiseFromUp` mapped onto screen coordinates where 0° is UP (-Y) and 90° is RIGHT (+X)
inline void polarPoint(int16_t cx, int16_t cy, float degCwFromUp, float radius, int16_t& outX, int16_t& outY) {
  const float rad = degCwFromUp * kDegToRad;
  outX = static_cast<int16_t>(std::lround(static_cast<float>(cx) + radius * std::sin(rad)));
  outY = static_cast<int16_t>(std::lround(static_cast<float>(cy) - radius * std::cos(rad)));
}
}  // namespace

GarminUI::GarminUI()
    : _tft(), _barSprite(&_tft), _stripSprite(&_tft) {}

bool GarminUI::begin() {
  {
    SpiBusGuard guard(SPI_DEV_TFT);
    if (!guard.acquired()) {
      return false;
    }
    _tft.init();
    _tft.invertDisplay(MATSYA_TFT_INVERT != 0);
    _tft.setRotation(1);  // 320x240 Landscape
    _tft.fillScreen(TFT_NAVY);
  }

  _barSprite.setColorDepth(16);
  void* barPtr = _barSprite.createSprite(kScreenW, kTopBarH);

  _stripSprite.setColorDepth(16);
  void* stripPtr = _stripSprite.createSprite(kScreenW, kStripH);

  Serial.printf("[GarminUI] Initialized 320x240 ST7789 | barSprite=%s stripSprite=%s | freeHeap=%lu B\n",
                barPtr ? "OK" : "FAIL",
                stripPtr ? "OK" : "FAIL",
                static_cast<unsigned long>(ESP.getFreeHeap()));
  return (barPtr != nullptr && stripPtr != nullptr);
}

GarminUI::Palette GarminUI::makePalette(ColorTheme theme) const {
  Palette p{};
  if (theme == THEME_DAY) {
    p.bg          = 0xFFFF;  // Pure crisp sunlight white
    p.panelBg     = 0xF7BE;  // Subtle off-white card
    p.headerBg    = 0x098C;  // Deep marine navy
    p.headerFg    = 0xFFFF;
    p.softBarBg   = 0x10C6;  // Dark slate soft-key bar
    p.softBarFg   = 0xFFFF;
    p.border      = 0x7BCF;  // Clean slate border
    p.textPrimary = 0x0000;  // Bold black ink
    p.textMuted   = 0x4A69;  // Charcoal secondary label
    p.targetArrow = 0x04E4;  // High-contrast emerald green
    p.currentVec  = 0x059B;  // Bright ocean cyan
    p.driftCrab   = 0xFC60;  // Marine amber
    p.good        = 0x04C3;  // >80% hotspot green
    p.warn        = 0xFD20;  // 60-79% hotspot amber-yellow
    p.danger      = 0xD800;  // Alert red
    p.ringStroke  = 0xBDF7;  // Light steel radar rings
  } else {
    // Night-vision red-on-black marine bridge palette
    p.bg          = 0x0000;  // True black
    p.panelBg     = 0x1000;  // Ultra-dim red panel
    p.headerBg    = 0x3800;  // Dark crimson bar
    p.headerFg    = 0xF800;  // Red text
    p.softBarBg   = 0x2000;
    p.softBarFg   = 0xE800;
    p.border      = 0x7800;
    p.textPrimary = 0xF800;  // Crisp night-vision crimson
    p.textMuted   = 0xA800;
    p.targetArrow = 0xFA00;  // Bright red-orange pointer
    p.currentVec  = 0xD000;
    p.driftCrab   = 0xFBE0;  // Amber-red cue
    p.good        = 0xF800;
    p.warn        = 0xC800;
    p.danger      = 0xF800;
    p.ringStroke  = 0x5800;
  }
  return p;
}

void GarminUI::showBootSplash(const char* subtitle) {
  SpiBusGuard guard(SPI_DEV_TFT);
  if (!guard.acquired()) {
    return;
  }
  _tft.fillScreen(0x098C);
  _tft.setTextDatum(MC_DATUM);
  _tft.setTextColor(TFT_WHITE, 0x098C);
  _tft.setTextFont(4);
  _tft.drawString("MATSYA AI", 160, 82);
  _tft.setTextFont(2);
  _tft.setTextColor(0x07FF, 0x098C);
  _tft.drawString("MARINE CHARTPLOTTER v1.0", 160, 114);
  _tft.setTextColor(0xDEDB, 0x098C);
  _tft.drawString(subtitle ? subtitle : "Initializing GNSS & SD...", 160, 152);
  _tft.setTextDatum(TL_DATUM);
}

void GarminUI::drawArrow(
    TFT_eSprite& sp,
    int16_t cx,
    int16_t cy,
    float angleRad,
    int16_t len,
    int16_t headLen,
    uint16_t color) {
  const float sx = std::sin(angleRad);
  const float cyDir = -std::cos(angleRad);
  const int16_t tipX = static_cast<int16_t>(std::lround(cx + len * sx));
  const int16_t tipY = static_cast<int16_t>(std::lround(cy + len * cyDir));

  // Thick double-pixel shaft for high readability at sea
  sp.drawLine(cx, cy, tipX, tipY, color);
  sp.drawLine(cx + 1, cy, tipX + 1, tipY, color);
  sp.drawLine(cx, cy + 1, tipX, tipY + 1, color);

  const float leftA  = angleRad - 2.65f;
  const float rightA = angleRad + 2.65f;
  const int16_t lx = static_cast<int16_t>(std::lround(tipX + headLen * std::sin(leftA)));
  const int16_t ly = static_cast<int16_t>(std::lround(tipY - headLen * std::cos(leftA)));
  const int16_t rx = static_cast<int16_t>(std::lround(tipX + headLen * std::sin(rightA)));
  const int16_t ry = static_cast<int16_t>(std::lround(tipY - headLen * std::cos(rightA)));
  sp.fillTriangle(tipX, tipY, lx, ly, rx, ry, color);
}

void GarminUI::drawBoxFrame(
    TFT_eSprite& sp,
    int16_t x,
    int16_t yScreen,
    int16_t w,
    int16_t h,
    int16_t originY,
    const Palette& pal,
    const char* label) {
  const int16_t y = yScreen - originY;
  sp.fillRect(x, y, w, h, pal.panelBg);
  sp.drawRect(x, y, w, h, pal.border);
  sp.fillRect(x + 1, y + 1, w - 2, 13, pal.headerBg);
  sp.setTextDatum(TL_DATUM);
  sp.setTextFont(1);
  sp.setTextColor(pal.headerFg, pal.headerBg);
  sp.drawString(label, x + 5, y + 4);
}

void GarminUI::drawTopStatusBar(
    const Palette& pal,
    const GpsFix& gps,
    const CompassState& compass,
    const MarineBundle& bundle,
    ColorTheme theme,
    bool sdMounted,
    const SyncProgress* syncOverride) {
  _barSprite.fillSprite(pal.headerBg);

  // 1. Satellite icon + GPS fix status
  _barSprite.drawCircle(11, 12, 5, gps.valid ? pal.good : pal.warn);
  _barSprite.drawLine(6, 7, 16, 17, gps.valid ? pal.good : pal.warn);
  char gpsBuf[20];
  std::snprintf(gpsBuf, sizeof(gpsBuf), "%s %uS", gps.valid ? "FIX" : "ACQ", gps.satellites);
  _barSprite.setTextDatum(TL_DATUM);
  _barSprite.setTextFont(1);
  _barSprite.setTextColor(gps.valid ? pal.headerFg : pal.warn, pal.headerBg);
  _barSprite.drawString(gpsBuf, 21, 8);

  // 2. Compass badge
  const char* magLabel = compass.calibrating ? "CAL..." : (compass.calibrated ? "MAG" : "UNCAL");
  const uint16_t magCol = compass.calibrated ? pal.headerFg : pal.warn;
  _barSprite.setTextColor(magCol, pal.headerBg);
  _barSprite.drawString(magLabel, 76, 8);

  // 3. Offline / SD / Syncing pill badge
  const bool syncing = (syncOverride != nullptr && syncOverride->active);
  const char* modeText = syncing ? "SYNCING" : (sdMounted ? "SD OFFLINE" : "MEM OFFLINE");
  const uint16_t pillBg = syncing ? pal.warn : (theme == THEME_DAY ? 0x0326 : 0x5800);
  _barSprite.fillRoundRect(122, 4, 78, 16, 3, pillBg);
  _barSprite.setTextDatum(MC_DATUM);
  _barSprite.setTextColor(pal.headerFg, pillBg);
  _barSprite.drawString(modeText, 161, 12);

  // 4. IST Clock + Date + Day/Night badge
  char timeBuf[24];
  if (gps.timeValid) {
    std::snprintf(timeBuf, sizeof(timeBuf), "%02u:%02u %02u/%02u", gps.hourIst, gps.minuteIst, gps.day, gps.month);
  } else {
    std::snprintf(timeBuf, sizeof(timeBuf), "%uPTS %s", static_cast<unsigned>(bundle.spotCount), theme == THEME_DAY ? "DAY" : "NGT");
  }
  _barSprite.setTextDatum(MR_DATUM);
  _barSprite.setTextColor(pal.headerFg, pal.headerBg);
  _barSprite.drawString(timeBuf, 314, 12);

  _barSprite.drawFastHLine(0, kTopBarH - 1, kScreenW, pal.border);

  SpiBusGuard guard(SPI_DEV_TFT);
  if (guard.acquired()) {
    _barSprite.pushSprite(0, 0);
  }
}

void GarminUI::drawBottomSoftKeyBar(
    const Palette& pal,
    UiPage page,
    bool targetLocked,
    bool calibrating,
    bool syncing) {
  _barSprite.fillSprite(pal.softBarBg);
  _barSprite.drawFastHLine(0, 0, kScreenW, pal.border);

  const char* pTag = (page == PAGE_COMPASS_NAV) ? "PAGE 1/3" : (page == PAGE_RADAR_PLOT ? "PAGE 2/3" : "PAGE 3/3");
  const char* labels[4] = {
      "< PREV",
      "NEXT >",
      calibrating ? "CANCEL" : (targetLocked ? "UNLOCK" : "LOCK"),
      syncing ? "SYNC..." : pTag,
  };

  for (int i = 0; i < 4; ++i) {
    const int16_t bx = i * 80;
    if (i > 0) {
      _barSprite.drawFastVLine(bx, 2, kBottomBarH - 4, pal.border);
    }
    const bool highlight = (i == 2 && targetLocked && !calibrating);
    if (highlight) {
      _barSprite.fillRect(bx + 2, 2, 76, kBottomBarH - 4, pal.targetArrow);
    }
    _barSprite.setTextDatum(MC_DATUM);
    _barSprite.setTextFont(1);
    _barSprite.setTextColor(highlight ? TFT_WHITE : pal.softBarFg, highlight ? pal.targetArrow : pal.softBarBg);
    _barSprite.drawString(labels[i], bx + 40, 11);
  }

  SpiBusGuard guard(SPI_DEV_TFT);
  if (guard.acquired()) {
    _barSprite.pushSprite(0, kScreenH - kBottomBarH);
  }
}

void GarminUI::drawPageCompassNav(
    TFT_eSprite& sp,
    int16_t originY,
    const Palette& pal,
    const GpsFix& gps,
    const CompassState& compass,
    const Spot& spot,
    bool targetLocked,
    const NavSolution& nav) {
  // Left Panel (0..149 x 0..193 relative to body)
  const int16_t leftW = 150;
  sp.drawFastVLine(leftW - 1, -originY, kBodyH, pal.border);

  const int16_t cx = 75;
  const int16_t cy = 84 - originY;
  const int16_t rOuter = 58;

  // Outer compass rings & static lubber line at 12 o'clock (bow)
  sp.drawCircle(cx, cy, rOuter, pal.border);
  sp.drawCircle(cx, cy, rOuter - 1, pal.border);
  sp.fillTriangle(cx, cy - rOuter - 7, cx - 4, cy - rOuter - 1, cx + 4, cy - rOuter - 1, pal.textPrimary);

  // Rotating degree ticks & N/E/S/W labels (-compass.trueHeading so North stays Earth-referenced)
  for (int deg = 0; deg < 360; deg += 30) {
    const float screenDeg = static_cast<float>(deg) - compass.trueHeading;
    int16_t x0, y0, x1, y1;
    polarPoint(cx, cy, screenDeg, rOuter - 2.0f, x0, y0);
    polarPoint(cx, cy, screenDeg, (deg % 90 == 0) ? (rOuter - 9.0f) : (rOuter - 5.0f), x1, y1);
    sp.drawLine(x0, y0, x1, y1, pal.textMuted);

    if (deg % 90 == 0) {
      int16_t lx, ly;
      polarPoint(cx, cy, screenDeg, rOuter - 16.0f, lx, ly);
      const char* card = (deg == 0) ? "N" : (deg == 90 ? "E" : (deg == 180 ? "S" : "W"));
      sp.setTextDatum(MC_DATUM);
      sp.setTextFont(1);
      sp.setTextColor(deg == 0 ? pal.danger : pal.textPrimary, pal.bg);
      sp.drawString(card, lx, ly);
    }
  }

  // Cyan Ocean Current Vector Arrow (shows direction current flows relative to boat bow)
  if (spot.current.speedKnots > 0.05f) {
    const float curRelRad = (spot.current.dirDeg - compass.trueHeading) * kDegToRad;
    drawArrow(sp, cx, cy, curRelRad, 32, 6, pal.currentVec);
  }

  // Amber Drift-Compensated Crab Angle Tick on compass rim
  if (nav.valid && std::fabs(nav.currentDriftAngleDeg) >= 1.5f) {
    int16_t dx, dy;
    polarPoint(cx, cy, nav.driftCompensatedSteerDeg, rOuter - 5.0f, dx, dy);
    sp.fillCircle(dx, dy, 4, pal.driftCrab);
  }

  // Bold Green Target Pointer Arrow toward selected/locked fishing spot
  if (nav.valid) {
    const float relTargetRad = nav.relativeSteeringDeg * kDegToRad;
    drawArrow(sp, cx, cy, relTargetRad, 44, 8, pal.targetArrow);
  }

  // Central Bow Heading Readout Pill
  sp.fillRoundRect(cx - 26, cy - 11, 52, 22, 4, pal.panelBg);
  sp.drawRoundRect(cx - 26, cy - 11, 52, 22, 4, pal.border);
  sp.setTextDatum(MC_DATUM);
  sp.setTextFont(2);
  sp.setTextColor(pal.textPrimary, pal.panelBg);
  char hdgClean[16];
  std::snprintf(hdgClean, sizeof(hdgClean), "%03d %s",
                static_cast<int>(std::lround(compass.trueHeading)) % 360,
                NavMath::headingToCardinal8(compass.trueHeading));
  sp.drawString(hdgClean, cx, cy);

  // Lower Steering Command & SOG/ETA Strip inside Left Panel
  char steerBuf[28];
  if (!nav.valid) {
    std::snprintf(steerBuf, sizeof(steerBuf), "NO TARGET SPOT");
  } else if (std::fabs(nav.relativeSteeringDeg) <= 4.0f) {
    std::snprintf(steerBuf, sizeof(steerBuf), "ON COURSE %03d",
                  static_cast<int>(std::lround(nav.trueBearingDeg)) % 360);
  } else {
    std::snprintf(steerBuf, sizeof(steerBuf), "STEER %s %d deg",
                  nav.relativeSteeringDeg > 0.0f ? "STBD R" : "PORT L",
                  static_cast<int>(std::lround(std::fabs(nav.relativeSteeringDeg))));
  }
  sp.fillRect(4, 152 - originY, leftW - 9, 18, pal.panelBg);
  sp.drawRect(4, 152 - originY, leftW - 9, 18, pal.border);
  sp.setTextDatum(MC_DATUM);
  sp.setTextFont(1);
  sp.setTextColor(nav.valid ? pal.targetArrow : pal.textMuted, pal.panelBg);
  sp.drawString(steerBuf, 75, 161 - originY);

  char etaBuf[28];
  if (nav.etaMinutes >= 0.0f) {
    std::snprintf(etaBuf, sizeof(etaBuf), "SOG %.1fkt  ETA %.0fm", gps.sogKnots, nav.etaMinutes);
  } else {
    std::snprintf(etaBuf, sizeof(etaBuf), "SOG %.1fkt  ETA --", gps.sogKnots);
  }
  sp.setTextColor(pal.textMuted, pal.bg);
  sp.drawString(etaBuf, 75, 180 - originY);

  // Right Panel (150..319 = 170 px wide, 4 Bordered Garmin Data Boxes)
  const int16_t rx = 153;
  const int16_t rw = 164;
  const int16_t bh = 45;

  // Box 1: TARGET SPOT
  drawBoxFrame(sp, rx, 3, rw, bh, originY, pal, targetLocked ? "TARGET SPOT [LOCKED]" : "TARGET SPOT [SEL]");
  char spotMain[28];
  std::snprintf(spotMain, sizeof(spotMain), "%s %s %u%%", spot.id, spot.species, spot.confidencePct);
  sp.setTextDatum(TL_DATUM);
  sp.setTextFont(2);
  sp.setTextColor(spot.confidencePct >= 80 ? pal.good : pal.warn, pal.panelBg);
  sp.drawString(spotMain, rx + 5, 19 - originY);
  sp.setTextFont(1);
  sp.setTextColor(pal.textMuted, pal.panelBg);
  sp.drawString(spot.name, rx + 5, 37 - originY);

  // Box 2: DIST / BRG + Drift-compensated crab heading
  drawBoxFrame(sp, rx, 51, rw, bh, originY, pal, "DIST / TRUE BRG");
  char distStr[16];
  NavMath::formatDistance(nav.valid ? nav.distanceMeters : -1.0f, distStr, sizeof(distStr));
  char dbLine[28];
  if (nav.valid) {
    std::snprintf(dbLine, sizeof(dbLine), "%s | %03d deg", distStr, static_cast<int>(std::lround(nav.trueBearingDeg)) % 360);
  } else {
    std::snprintf(dbLine, sizeof(dbLine), "-- | --- deg");
  }
  sp.setTextFont(2);
  sp.setTextColor(pal.textPrimary, pal.panelBg);
  sp.drawString(dbLine, rx + 5, 67 - originY);
  char crabLine[28];
  std::snprintf(crabLine, sizeof(crabLine), "DRIFT HDG: %03d (%+.0f)",
                static_cast<int>(std::lround(nav.driftCompensatedHeading)) % 360,
                nav.currentDriftAngleDeg);
  sp.setTextFont(1);
  sp.setTextColor(pal.driftCrab, pal.panelBg);
  sp.drawString(crabLine, rx + 5, 85 - originY);

  // Box 3: SEA TEMP (SST)
  drawBoxFrame(sp, rx, 99, rw, bh, originY, pal, "SEA TEMP (SST)");
  char sstLine[24];
  std::snprintf(sstLine, sizeof(sstLine), "%.1f C  %s", spot.sstC, spot.thermalFront ? "FRONT" : "STABLE");
  sp.setTextFont(2);
  sp.setTextColor(spot.thermalFront ? pal.good : pal.textPrimary, pal.panelBg);
  sp.drawString(sstLine, rx + 5, 115 - originY);
  char depLine[24];
  std::snprintf(depLine, sizeof(depLine), "DEPTH: %.0f m", spot.depthM);
  sp.setTextFont(1);
  sp.setTextColor(pal.textMuted, pal.panelBg);
  sp.drawString(depLine, rx + 5, 133 - originY);

  // Box 4: OCEAN CURRENT
  drawBoxFrame(sp, rx, 147, rw, bh, originY, pal, "OCEAN CURRENT");
  char curLine[28];
  std::snprintf(curLine, sizeof(curLine), "%.1f kt %s (%03d)",
                spot.current.speedKnots,
                spot.current.cardinal,
                static_cast<int>(std::lround(spot.current.dirDeg)) % 360);
  sp.setTextFont(2);
  sp.setTextColor(pal.currentVec, pal.panelBg);
  sp.drawString(curLine, rx + 5, 163 - originY);
  char latLonLine[28];
  std::snprintf(latLonLine, sizeof(latLonLine), "%.3fN %.3fE", spot.latitude, spot.longitude);
  sp.setTextFont(1);
  sp.setTextColor(pal.textMuted, pal.panelBg);
  sp.drawString(latLonLine, rx + 5, 181 - originY);
}

void GarminUI::drawPageRadarPlot(
    TFT_eSprite& sp,
    int16_t originY,
    const Palette& pal,
    const GpsFix& gps,
    const CompassState& compass,
    const MarineBundle& bundle,
    size_t selectedIdx,
    bool targetLocked,
    const NavSolution& nav) {
  const int16_t cx = 160;
  const int16_t cy = 92 - originY;
  const int16_t r5 = 82;   // 5 km outer ring
  const int16_t r3 = 49;   // 3 km middle ring
  const int16_t r1 = 17;   // 1 km inner ring

  sp.drawCircle(cx, cy, r5, pal.ringStroke);
  sp.drawCircle(cx, cy, r3, pal.ringStroke);
  sp.drawCircle(cx, cy, r1, pal.ringStroke);
  sp.drawFastHLine(cx - r5, cy, r5 * 2, pal.ringStroke);
  sp.drawFastVLine(cx, cy - r5, r5 * 2, pal.ringStroke);

  sp.setTextDatum(TL_DATUM);
  sp.setTextFont(1);
  sp.setTextColor(pal.textMuted, pal.bg);
  sp.drawString("1k", cx + r1 - 6, cy + 2);
  sp.drawString("3k", cx + r3 - 8, cy + 2);
  sp.drawString("5k", cx + r5 - 10, cy + 2);

  // Heading-up North bug on outer perimeter
  int16_t nx, ny;
  polarPoint(cx, cy, -compass.trueHeading, r5 + 7.0f, nx, ny);
  sp.fillCircle(nx, ny, 7, pal.danger);
  sp.setTextDatum(MC_DATUM);
  sp.setTextColor(TFT_WHITE, pal.danger);
  sp.drawString("N", nx, ny);

  // Directional Ocean Current flow overlay vector (top-left of radar)
  const float curRelRad = (bundle.conditions.current.dirDeg - compass.trueHeading) * kDegToRad;
  drawArrow(sp, 32, 34 - originY, curRelRad, 18, 5, pal.currentVec);
  sp.setTextDatum(TL_DATUM);
  sp.setTextColor(pal.currentVec, pal.bg);
  char cTag[18];
  std::snprintf(cTag, sizeof(cTag), "%.1fkt %s", bundle.conditions.current.speedKnots, bundle.conditions.current.cardinal);
  sp.drawString(cTag, 6, 56 - originY);

  // Plot all cached hotspots in heading-up radar space
  for (size_t i = 0; i < bundle.spotCount; ++i) {
    const Spot& s = bundle.spots[i];
    const float distKm = static_cast<float>(
        NavMath::haversineDistanceMeters(gps.latitude, gps.longitude, s.latitude, s.longitude) * 0.001);
    const float trueBrg = NavMath::computeTrueBearingDeg(gps.latitude, gps.longitude, s.latitude, s.longitude);
    const float relDeg  = NavMath::wrap180(trueBrg - compass.trueHeading);

    const bool outOfRange = (distKm > 5.0f);
    const float rPx = outOfRange ? static_cast<float>(r5) : (distKm / 5.0f) * static_cast<float>(r5);
    int16_t sx, sy;
    polarPoint(cx, cy, relDeg, rPx, sx, sy);

    const uint16_t col = (s.confidencePct >= 80) ? pal.good : ((s.confidencePct >= 60) ? pal.warn : pal.currentVec);
    if (outOfRange) {
      sp.drawCircle(sx, sy, 4, col);
      sp.fillCircle(sx, sy, 2, col);
    } else {
      sp.fillCircle(sx, sy, 4, col);
    }

    if (i == selectedIdx) {
      sp.drawRect(sx - 7, sy - 7, 15, 15, targetLocked ? pal.targetArrow : pal.textPrimary);
      if (targetLocked) {
        sp.drawLine(cx, cy, sx, sy, pal.targetArrow);
      }
    }
    sp.setTextDatum(TL_DATUM);
    sp.setTextFont(1);
    sp.setTextColor(col, pal.bg);
    sp.drawString(s.id, sx + 6, sy - 4);
  }

  // Own Vessel Triangle centered at radar origin
  sp.fillTriangle(cx, cy - 7, cx - 5, cy + 5, cx + 5, cy + 5, pal.textPrimary);

  // Radar Top-Right & Bottom Telemetry Summary Strip
  sp.setTextDatum(TR_DATUM);
  sp.setTextColor(pal.textMuted, pal.bg);
  sp.drawString("HDG-UP 5km", 314, 6 - originY);

  if (bundle.spotCount > 0 && selectedIdx < bundle.spotCount) {
    const Spot& sel = bundle.spots[selectedIdx];
    char dStr[16];
    NavMath::formatDistance(nav.valid ? nav.distanceMeters : -1.0f, dStr, sizeof(dStr));
    char foot[44];
    std::snprintf(foot, sizeof(foot), "%s %s (%s) | %s | %u%%",
                  targetLocked ? "LOCK:" : "SEL:",
                  sel.id,
                  sel.species,
                  dStr,
                  sel.confidencePct);
    sp.fillRect(0, 176 - originY, kScreenW, 18, pal.panelBg);
    sp.drawFastHLine(0, 176 - originY, kScreenW, pal.border);
    sp.setTextDatum(MC_DATUM);
    sp.setTextFont(1);
    sp.setTextColor(targetLocked ? pal.targetArrow : pal.textPrimary, pal.panelBg);
    sp.drawString(foot, 160, 185 - originY);
  }
}

void GarminUI::drawPageConditions(
    TFT_eSprite& sp,
    int16_t originY,
    const Palette& pal,
    const SeaConditions& cond,
    const MarineBundle& bundle,
    const GpsFix& gps) {
  const int16_t cw = 154;
  const int16_t ch = 52;
  const int16_t colX[2] = {4, 162};
  const int16_t rowY[3] = {4, 60, 116};

  // Card 1: SST
  drawBoxFrame(sp, colX[0], rowY[0], cw, ch, originY, pal, "SEA SURFACE TEMP (SST)");
  char buf[32];
  std::snprintf(buf, sizeof(buf), "%.1f C  %s", cond.sstC, cond.thermalFront ? "FRONT" : "STABLE");
  sp.setTextDatum(TL_DATUM);
  sp.setTextFont(2);
  sp.setTextColor(cond.thermalFront ? pal.good : pal.textPrimary, pal.panelBg);
  sp.drawString(buf, colX[0] + 6, rowY[0] + 20 - originY);
  sp.setTextFont(1);
  sp.setTextColor(pal.textMuted, pal.panelBg);
  sp.drawString("Thermal front fish cue", colX[0] + 6, rowY[0] + 40 - originY);

  // Card 2: OCEAN CURRENT
  drawBoxFrame(sp, colX[1], rowY[0], cw, ch, originY, pal, "OCEAN CURRENT");
  std::snprintf(buf, sizeof(buf), "%.1f kt  %s (%03d)",
                cond.current.speedKnots, cond.current.cardinal, static_cast<int>(std::lround(cond.current.dirDeg)) % 360);
  sp.setTextFont(2);
  sp.setTextColor(pal.currentVec, pal.panelBg);
  sp.drawString(buf, colX[1] + 6, rowY[0] + 20 - originY);
  sp.setTextFont(1);
  sp.setTextColor(pal.textMuted, pal.panelBg);
  sp.drawString("Vector set & drift", colX[1] + 6, rowY[0] + 40 - originY);

  // Card 3: WAVE HEIGHT
  drawBoxFrame(sp, colX[0], rowY[1], cw, ch, originY, pal, "SIGNIF WAVE HEIGHT");
  std::snprintf(buf, sizeof(buf), "%.2f m @ %.1fs", cond.waveHeightM, cond.wavePeriodS);
  sp.setTextFont(2);
  sp.setTextColor(cond.waveHeightM >= 2.5f ? pal.danger : pal.textPrimary, pal.panelBg);
  sp.drawString(buf, colX[0] + 6, rowY[1] + 20 - originY);
  sp.setTextFont(1);
  sp.setTextColor(pal.textMuted, pal.panelBg);
  sp.drawString(cond.waveHeightM >= 2.5f ? "CAUTION: Rough swell" : "Moderate coastal sea", colX[0] + 6, rowY[1] + 40 - originY);

  // Card 4: WIND
  drawBoxFrame(sp, colX[1], rowY[1], cw, ch, originY, pal, "SURFACE WIND");
  std::snprintf(buf, sizeof(buf), "%.1f kt  %s", cond.windSpeedKnots, cond.windDir);
  sp.setTextFont(2);
  sp.setTextColor(cond.windSpeedKnots >= 24.0f ? pal.danger : pal.textPrimary, pal.panelBg);
  sp.drawString(buf, colX[1] + 6, rowY[1] + 20 - originY);
  sp.setTextFont(1);
  sp.setTextColor(pal.textMuted, pal.panelBg);
  std::snprintf(buf, sizeof(buf), "GPS HDOP %.1f | %s", gps.hdop, gps.valid ? "3D FIX" : "SEARCH");
  sp.drawString(buf, colX[1] + 6, rowY[1] + 40 - originY);

  // Card 5: TIDE STATE
  drawBoxFrame(sp, colX[0], rowY[2], cw, ch, originY, pal, "TIDE STATE");
  sp.setTextFont(2);
  sp.setTextColor(pal.textPrimary, pal.panelBg);
  sp.drawString(cond.tideState, colX[0] + 6, rowY[2] + 20 - originY);
  sp.setTextFont(1);
  sp.setTextColor(pal.textMuted, pal.panelBg);
  sp.drawString(bundle.region, colX[0] + 6, rowY[2] + 40 - originY);

  // Card 6: OPTIMAL WINDOW
  drawBoxFrame(sp, colX[1], rowY[2], cw, ch, originY, pal, "OPTIMAL WINDOW");
  sp.setTextFont(2);
  sp.setTextColor(pal.good, pal.panelBg);
  sp.drawString(cond.optimalWindow, colX[1] + 6, rowY[2] + 20 - originY);
  sp.setTextFont(1);
  sp.setTextColor(pal.textMuted, pal.panelBg);
  sp.drawString(bundle.generatedAt, colX[1] + 6, rowY[2] + 40 - originY);

  // Bottom Safety Strip inside Conditions page (independent of ML hotspot scores)
  sp.fillRect(4, 173 - originY, 312, 18, pal.panelBg);
  sp.drawRect(4, 173 - originY, 312, 18, pal.border);
  sp.setTextDatum(MC_DATUM);
  sp.setTextFont(1);
  sp.setTextColor(pal.textPrimary, pal.panelBg);
  char safeLine[44];
  std::snprintf(safeLine, sizeof(safeLine), "MARINE SAFETY: %s (INDEPENDENT)", cond.safetyStatus);
  sp.drawString(safeLine, 160, 182 - originY);
}

void GarminUI::drawCalibrationBody(
    TFT_eSprite& sp,
    int16_t originY,
    const Palette& pal,
    const CompassState& compass) {
  sp.setTextDatum(MC_DATUM);
  sp.setTextFont(2);
  sp.setTextColor(pal.warn, pal.bg);
  sp.drawString("COMPASS CALIBRATION (10s)", 160, 22 - originY);

  sp.setTextFont(1);
  sp.setTextColor(pal.textPrimary, pal.bg);
  sp.drawString("Rotate unit slowly in a FIGURE-8 motion", 160, 44 - originY);

  // Figure-eight guide loops
  sp.drawCircle(122, 86 - originY, 26, pal.currentVec);
  sp.drawCircle(198, 86 - originY, 26, pal.currentVec);
  sp.fillCircle(160, 86 - originY, 5, pal.targetArrow);

  // Live progress bar
  const int16_t barW = 240;
  const int16_t fillW = static_cast<int16_t>((barW * compass.calProgressPct) / 100);
  sp.drawRect(40, 128 - originY, barW, 18, pal.border);
  if (fillW > 2) {
    sp.fillRect(41, 129 - originY, fillW - 2, 16, pal.good);
  }

  char pctBuf[20];
  std::snprintf(pctBuf, sizeof(pctBuf), "%u%% Complete", compass.calProgressPct);
  sp.setTextFont(2);
  sp.setTextColor(pal.textPrimary, pal.bg);
  sp.drawString(pctBuf, 160, 158 - originY);

  char rawBuf[40];
  std::snprintf(rawBuf, sizeof(rawBuf), "RAW X:%d Y:%d Z:%d", compass.rawX, compass.rawY, compass.rawZ);
  sp.setTextFont(1);
  sp.setTextColor(pal.textMuted, pal.bg);
  sp.drawString(rawBuf, 160, 180 - originY);
}

void GarminUI::drawBodyPass(
    int16_t originY,
    UiPage page,
    const Palette& pal,
    const GpsFix& gps,
    const CompassState& compass,
    const MarineBundle& bundle,
    size_t selectedIdx,
    bool targetLocked,
    const NavSolution& nav) {
  _stripSprite.fillSprite(pal.bg);

  if (compass.calibrating) {
    drawCalibrationBody(_stripSprite, originY, pal, compass);
  } else if (page == PAGE_COMPASS_NAV) {
    Spot activeSpot;
    if (bundle.spotCount > 0 && selectedIdx < bundle.spotCount) {
      activeSpot = bundle.spots[selectedIdx];
    }
    drawPageCompassNav(_stripSprite, originY, pal, gps, compass, activeSpot, targetLocked, nav);
  } else if (page == PAGE_RADAR_PLOT) {
    drawPageRadarPlot(_stripSprite, originY, pal, gps, compass, bundle, selectedIdx, targetLocked, nav);
  } else {
    drawPageConditions(_stripSprite, originY, pal, bundle.conditions, bundle, gps);
  }

  SpiBusGuard guard(SPI_DEV_TFT);
  if (guard.acquired()) {
    _stripSprite.pushSprite(0, kBodyY + originY);
  }
}

void GarminUI::renderFrame(
    UiPage page,
    ColorTheme theme,
    const GpsFix& gps,
    const CompassState& compass,
    const MarineBundle& bundle,
    size_t selectedIdx,
    bool targetLocked,
    const NavSolution& nav,
    bool sdMounted) {
  const Palette pal = makePalette(theme);
  drawTopStatusBar(pal, gps, compass, bundle, theme, sdMounted, nullptr);
  drawBodyPass(0, page, pal, gps, compass, bundle, selectedIdx, targetLocked, nav);
  drawBodyPass(kStripH, page, pal, gps, compass, bundle, selectedIdx, targetLocked, nav);
  drawBottomSoftKeyBar(pal, page, targetLocked, compass.calibrating, false);
}

void GarminUI::renderSyncOverlay(ColorTheme theme, const SyncProgress& progress) {
  const Palette pal = makePalette(theme);
  GpsFix dummyGps{};
  CompassState dummyComp{};
  MarineBundle dummyBundle{};
  drawTopStatusBar(pal, dummyGps, dummyComp, dummyBundle, theme, true, &progress);

  for (int pass = 0; pass < 2; ++pass) {
    const int16_t originY = pass * kStripH;
    _stripSprite.fillSprite(pal.bg);

    _stripSprite.fillRect(20, 26 - originY, 280, 140, pal.panelBg);
    _stripSprite.drawRect(20, 26 - originY, 280, 140, pal.border);
    _stripSprite.fillRect(21, 27 - originY, 278, 22, pal.headerBg);

    _stripSprite.setTextDatum(MC_DATUM);
    _stripSprite.setTextFont(2);
    _stripSprite.setTextColor(pal.headerFg, pal.headerBg);
    _stripSprite.drawString("HARBOUR WI-FI SYNC", 160, 38 - originY);

    _stripSprite.setTextColor(pal.textPrimary, pal.panelBg);
    _stripSprite.drawString(progress.stage, 160, 72 - originY);

    const int16_t barW = 236;
    const int16_t fillW = static_cast<int16_t>((barW * progress.pct) / 100);
    _stripSprite.drawRect(42, 92 - originY, barW, 20, pal.border);
    if (fillW > 2) {
      _stripSprite.fillRect(43, 93 - originY, fillW - 2, 18, progress.active ? pal.currentVec : (progress.success ? pal.good : pal.danger));
    }

    _stripSprite.setTextFont(1);
    _stripSprite.setTextColor(pal.textMuted, pal.panelBg);
    _stripSprite.drawString(progress.detail, 160, 128 - originY);

    char pctBuf[16];
    std::snprintf(pctBuf, sizeof(pctBuf), "%u%%", progress.pct);
    _stripSprite.drawString(pctBuf, 160, 146 - originY);

    SpiBusGuard guard(SPI_DEV_TFT);
    if (guard.acquired()) {
      _stripSprite.pushSprite(0, kBodyY + originY);
    }
  }

  drawBottomSoftKeyBar(pal, PAGE_COMPASS_NAV, false, false, progress.active);
}

#endif
