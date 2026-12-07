#pragma once

#include "config.h"

// ============================================================================
// Pure C++ Maritime Navigation & Vector Drift Math (Host + ESP32 Compatible)
// ============================================================================
namespace NavMath {

float wrap360(float deg);
float wrap180(float deg);

double haversineDistanceMeters(double lat1Deg, double lon1Deg, double lat2Deg, double lon2Deg);
float  computeTrueBearingDeg(double lat1Deg, double lon1Deg, double lat2Deg, double lon2Deg);
float  computeRelativeSteeringDeg(float targetBearingDeg, float vesselHeadingDeg);

/**
 * Maritime current-triangle drift compensation.
 * Given desired Track Over Ground (`targetBearingDeg`), vessel speed through water
 * (`vesselSpeedKnots`, or `fallbackCruiseKnots` when nearly stationary), and ocean current
 * flowing TOWARDS `currentSetDeg` at `currentSpeedKnots`, computes the steered true heading
 * that cancels cross-track current set and outputs the signed crab angle in degrees.
 */
float computeDriftCompensatedHeading(
    float targetBearingDeg,
    float vesselSpeedKnots,
    float currentSpeedKnots,
    float currentSetDeg,
    float& outCrabAngleDeg,
    float fallbackCruiseKnots = DEFAULT_CRUISE_KNOTS);

/** Returns ETA in minutes, or -1.0f if SOG is below 0.3 kt threshold. */
float computeEtaMinutes(float distanceMeters, float sogKnots);

/** Formats distance as "420 m" (<1 km) or "4.2 km" (>=1 km). */
void formatDistance(float distanceMeters, char* outBuf, size_t outSize);

/** Converts bearing [0..360) into 8-point compass cardinal ("N", "NE", ...). */
const char* headingToCardinal8(float deg);

}  // namespace NavMath

// ============================================================================
// Hardware Sensor Fusion Engine (UART2 u-blox GNSS + I2C MLX90393 + NVS)
// ============================================================================
#ifdef ARDUINO

#include <Adafruit_MLX90393.h>
#include <Preferences.h>
#include <TinyGPSPlus.h>

class NavEngine {
public:
  NavEngine() = default;

  bool begin();
  void update();  // Non-blocking poll of UART2 GNSS stream + I2C QMC5883L

  void startCompassCalibration();
  void cancelCompassCalibration();
  bool isCalibrating() const { return _compass.calibrating; }

  void     setMagneticDeclination(float deg) { _declinationDeg = deg; }
  float    magneticDeclination() const { return _declinationDeg; }
  void     setMaxHdopWarning(float maxHdop) { _maxHdopWarn = maxHdop; }
  uint32_t gpsCharsProcessed() const { return _gpsChars; }

  const GpsFix&       gps() const { return _gps; }
  const CompassState& compass() const { return _compass; }

  NavSolution computeNavSolution(const Spot& target) const;

private:
  TinyGPSPlus       _tinyGps;
  Adafruit_MLX90393 _mlx;
  Preferences       _prefs;

  GpsFix       _gps;
  CompassState _compass;

  // Hard-iron & soft-iron MLX90393 calibration bounds in uT (loaded/saved in ESP32 NVS)
  float    _minX = -45.0f, _maxX = 45.0f;
  float    _minY = -45.0f, _maxY = 45.0f;
  float    _minZ = -45.0f, _maxZ = 45.0f;
  float    _declinationDeg  = MAG_DECLINATION_DEG;
  float    _maxHdopWarn     = 3.5f;

  // Circular exponential filter & GPS integrity tracking
  bool     _filterSeeded    = false;
  float    _sinAvg          = 0.0f;
  float    _cosAvg          = 1.0f;
  uint32_t _lastMagPollMs   = 0;
  uint32_t _lastMlxProbeMs  = 0;
  uint32_t _calStartMs      = 0;
  uint32_t _gpsChars        = 0;
  double   _prevValidLat    = 0.0;
  double   _prevValidLon    = 0.0;
  uint32_t _prevValidMs     = 0;
  uint8_t  _jumpStreak      = 0;

  bool probeAndInitMlx();
  void pollGps();
  void pollCompass();
  void loadCalibrationFromNvs();
  void saveCalibrationToNvs();
  void applyUtcToIst(uint16_t utcY, uint8_t utcM, uint8_t utcD, uint8_t utcH, uint8_t utcMin, uint8_t utcS);
};

#endif
