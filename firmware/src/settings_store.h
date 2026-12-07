#pragma once

#include <stdint.h>
#include "config.h"

struct MarineSettings {
  // Display & Units
  uint8_t  theme;
  bool     unitsNm;
  bool     speedKmh;
  float    magDeclinationDeg;

  // Map Layers (8 configurable layers)
  bool     showGrid;
  bool     showPfz;
  bool     showLanding;
  bool     showBathy;
  bool     showMpa;
  bool     showTrack;
  bool     showWaypoints;
  bool     showBoat;

  // Sync & Safety Thresholds
  bool     autoSyncEnabled;
  uint16_t syncRetryMin;
  float    maxWaveM;
  float    maxWindKnots;
  float    minCoastWarnKm;
  float    maxHdopWarn;
  uint16_t gpsStaleSec;
  float    anchorRadiusM;

  // Credentials (stored cleanly in NVS rather than hardcoded in source)
  char     wifiSsid[33];
  char     wifiPass[65];
  char     syncUrl[96];

  MarineSettings();
  void resetDefaults();
};

class SettingsStore {
public:
  static bool load(MarineSettings& out);
  static bool save(const MarineSettings& in);
};
