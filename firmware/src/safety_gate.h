#pragma once

#include <stdint.h>
#include <stddef.h>
#include "config.h"

enum SafetySeverity : uint8_t {
  SG_INFO     = 0,
  SG_WARNING  = 1,
  SG_CRITICAL = 2
};

enum SafetyAlertCode : uint8_t {
  SGC_NONE            = 0,
  SGC_GPS_LOST        = 1,
  SGC_GPS_STALE       = 2,
  SGC_HDOP_DEGRADED   = 3,
  SGC_GPS_JUMP        = 4,
  SGC_HIGH_WAVE       = 5,
  SGC_HIGH_WIND       = 6,
  SGC_OFFICIAL_WARN   = 7,
  SGC_LOW_VISIBILITY  = 8,
  SGC_SHORE_PROX      = 9,
  SGC_MPA_ZONE        = 10,
  SGC_TARGET_ON_SHORE = 11,
  SGC_COMPASS_FAULT   = 12,
  SGC_SD_ABSENT       = 13,
  SGC_SYNC_STALE      = 14,
  SGC_MOB_ACTIVE      = 15,
  SGC_ANCHOR_DRAG     = 16,
  SGC_COUNT           = 17
};

struct SafetyAlertRecord {
  uint8_t  code;
  uint8_t  severity;
  bool     active;
  bool     acknowledged;
  uint32_t raisedAtMs;
  uint32_t updatedAtMs;
  char     title[24];
  char     detail[48];
  char     action[36];
};

class SafetyGateManager {
public:
  static constexpr size_t MAX_ACTIVE  = 16;
  static constexpr size_t MAX_HISTORY = 16;

  SafetyGateManager();

  void reset();

  void evaluate(
      const GpsFix& gps,
      const CompassState& compass,
      const MarineBundle& bundle,
      bool sdPresent,
      uint8_t syncFailures,
      const char* syncErr,
      float maxWaveM,
      float maxWindKnots,
      bool mobActive,
      bool anchorAlarm,
      float anchorDriftM,
      double targetLat,
      double targetLon,
      bool targetValid,
      uint32_t nowMs);

  const SafetyAlertRecord* highestUnacked() const;
  const SafetyAlertRecord* highestActive() const;

  uint8_t activeCount() const { return activeCount_; }
  uint8_t unackedCount() const;
  uint8_t highestActiveSeverity() const;
  const SafetyAlertRecord* activeAt(size_t idx) const;

  uint8_t historyCount() const { return historyCount_; }
  const SafetyAlertRecord* historyAt(size_t newestFirstIdx) const;

  void acknowledgeHighest();
  void acknowledgeAll();

  float coastDistanceMeters(double lat, double lon) const { return lastCoastDistM_; }
  static float computeCoastDistanceMeters(double lat, double lon);
  static bool  isPointEastOfCoast(double lat, double lon);
  static bool  isInsideProtectedArea(double lat, double lon, char* outName, size_t outCap);
  static const char* severityLabel(uint8_t sev);

private:
  SafetyAlertRecord active_[MAX_ACTIVE];
  uint8_t           activeCount_;

  SafetyAlertRecord history_[MAX_HISTORY];
  uint8_t           historyHead_;
  uint8_t           historyCount_;

  bool              wasActive_[SGC_COUNT];
  uint8_t           prevSeverity_[SGC_COUNT];
  bool              acked_[SGC_COUNT];
  uint32_t          firstRaisedMs_[SGC_COUNT];

  float             lastCoastDistM_;

  void raiseCondition(
      uint8_t code,
      uint8_t severity,
      const char* title,
      const char* detail,
      const char* action,
      uint32_t nowMs);

  void pushHistory(const SafetyAlertRecord& rec);
};

extern SafetyGateManager gSafetyGate;
