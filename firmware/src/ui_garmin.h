#pragma once

#include "config.h"

#ifdef ARDUINO

#include <TFT_eSPI.h>

class GarminUI {
public:
  GarminUI();

  bool begin();

  void showBootSplash(const char* subtitle);

  void renderFrame(
      UiPage page,
      ColorTheme theme,
      const GpsFix& gps,
      const CompassState& compass,
      const MarineBundle& bundle,
      size_t selectedIdx,
      bool targetLocked,
      const NavSolution& nav,
      bool sdMounted);

  void renderSyncOverlay(ColorTheme theme, const SyncProgress& progress);

private:
  static constexpr int16_t kScreenW      = 320;
  static constexpr int16_t kScreenH      = 240;
  static constexpr int16_t kTopBarH      = 24;
  static constexpr int16_t kBottomBarH   = 22;
  static constexpr int16_t kBodyY        = kTopBarH;                               // 24
  static constexpr int16_t kBodyH        = kScreenH - kTopBarH - kBottomBarH;      // 194
  static constexpr int16_t kStripH       = 97;                                     // Half of 194 px -> 2 clean sprite passes (62 KB)

  struct Palette {
    uint16_t bg;
    uint16_t panelBg;
    uint16_t headerBg;
    uint16_t headerFg;
    uint16_t softBarBg;
    uint16_t softBarFg;
    uint16_t border;
    uint16_t textPrimary;
    uint16_t textMuted;
    uint16_t targetArrow;
    uint16_t currentVec;
    uint16_t driftCrab;
    uint16_t good;
    uint16_t warn;
    uint16_t danger;
    uint16_t ringStroke;
  };

  TFT_eSPI    _tft;
  TFT_eSprite _barSprite;    // 320 x 24 x 2B = 15.3 KB
  TFT_eSprite _stripSprite;  // 320 x 97 x 2B = 62.1 KB

  Palette makePalette(ColorTheme theme) const;

  void drawTopStatusBar(
      const Palette& pal,
      const GpsFix& gps,
      const CompassState& compass,
      const MarineBundle& bundle,
      ColorTheme theme,
      bool sdMounted,
      const SyncProgress* syncOverride);

  void drawBottomSoftKeyBar(
      const Palette& pal,
      UiPage page,
      bool targetLocked,
      bool calibrating,
      bool syncing);

  void drawBodyPass(
      int16_t originY,
      UiPage page,
      const Palette& pal,
      const GpsFix& gps,
      const CompassState& compass,
      const MarineBundle& bundle,
      size_t selectedIdx,
      bool targetLocked,
      const NavSolution& nav);

  void drawPageCompassNav(
      TFT_eSprite& sp,
      int16_t originY,
      const Palette& pal,
      const GpsFix& gps,
      const CompassState& compass,
      const Spot& spot,
      bool targetLocked,
      const NavSolution& nav);

  void drawPageRadarPlot(
      TFT_eSprite& sp,
      int16_t originY,
      const Palette& pal,
      const GpsFix& gps,
      const CompassState& compass,
      const MarineBundle& bundle,
      size_t selectedIdx,
      bool targetLocked,
      const NavSolution& nav);

  void drawPageConditions(
      TFT_eSprite& sp,
      int16_t originY,
      const Palette& pal,
      const SeaConditions& cond,
      const MarineBundle& bundle,
      const GpsFix& gps);

  void drawCalibrationBody(
      TFT_eSprite& sp,
      int16_t originY,
      const Palette& pal,
      const CompassState& compass);

  void drawBoxFrame(
      TFT_eSprite& sp,
      int16_t x,
      int16_t yScreen,
      int16_t w,
      int16_t h,
      int16_t originY,
      const Palette& pal,
      const char* label);

  void drawArrow(
      TFT_eSprite& sp,
      int16_t cx,
      int16_t cy,
      float angleRad,
      int16_t len,
      int16_t headLen,
      uint16_t color);
};

#endif
