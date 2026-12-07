#include "nav_engine.h"

#include <cmath>
#include <cstdio>

#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

namespace NavMath {

static constexpr double kDegToRad = M_PI / 180.0;
static constexpr double kRadToDeg = 180.0 / M_PI;
static constexpr double kEarthRadiusM = 6371000.0;

float wrap360(float deg) {
  float r = std::fmod(deg, 360.0f);
  if (r < 0.0f) {
    r += 360.0f;
  }
  return (r >= 359.9999f) ? 0.0f : r;
}

float wrap180(float deg) {
  float r = wrap360(deg);
  if (r > 180.0f) {
    r -= 360.0f;
  }
  return r;
}

double haversineDistanceMeters(double lat1Deg, double lon1Deg, double lat2Deg, double lon2Deg) {
  const double dLat = (lat2Deg - lat1Deg) * kDegToRad;
  const double dLon = (lon2Deg - lon1Deg) * kDegToRad;
  const double lat1 = lat1Deg * kDegToRad;
  const double lat2 = lat2Deg * kDegToRad;

  const double sinHalfLat = std::sin(dLat * 0.5);
  const double sinHalfLon = std::sin(dLon * 0.5);
  const double a = sinHalfLat * sinHalfLat +
                   std::cos(lat1) * std::cos(lat2) * sinHalfLon * sinHalfLon;
  const double clampedA = (a < 0.0) ? 0.0 : ((a > 1.0) ? 1.0 : a);
  const double c = 2.0 * std::atan2(std::sqrt(clampedA), std::sqrt(1.0 - clampedA));
  return kEarthRadiusM * c;
}

float computeTrueBearingDeg(double lat1Deg, double lon1Deg, double lat2Deg, double lon2Deg) {
  const double lat1 = lat1Deg * kDegToRad;
  const double lat2 = lat2Deg * kDegToRad;
  const double dLon = (lon2Deg - lon1Deg) * kDegToRad;

  const double y = std::sin(dLon) * std::cos(lat2);
  const double x = std::cos(lat1) * std::sin(lat2) -
                   std::sin(lat1) * std::cos(lat2) * std::cos(dLon);
  return wrap360(static_cast<float>(std::atan2(y, x) * kRadToDeg));
}

float computeRelativeSteeringDeg(float targetBearingDeg, float vesselHeadingDeg) {
  return wrap180(targetBearingDeg - vesselHeadingDeg);
}

float computeDriftCompensatedHeading(
    float targetBearingDeg,
    float vesselSpeedKnots,
    float currentSpeedKnots,
    float currentSetDeg,
    float& outCrabAngleDeg,
    float fallbackCruiseKnots) {
  const float boatSpeed = (vesselSpeedKnots >= 1.5f) ? vesselSpeedKnots : fallbackCruiseKnots;
  if (currentSpeedKnots <= 0.05f || boatSpeed <= 0.2f) {
    outCrabAngleDeg = 0.0f;
    return wrap360(targetBearingDeg);
  }

  // Positive cross-track current pushes vessel right of intended course; steer left (-crab) into current
  const float angleDiffRad = wrap180(currentSetDeg - targetBearingDeg) * static_cast<float>(kDegToRad);
  float sinCrab = -(currentSpeedKnots / boatSpeed) * std::sin(angleDiffRad);
  if (sinCrab > 0.94f) {
    sinCrab = 0.94f;
  } else if (sinCrab < -0.94f) {
    sinCrab = -0.94f;
  }
  outCrabAngleDeg = std::asin(sinCrab) * static_cast<float>(kRadToDeg);
  return wrap360(targetBearingDeg + outCrabAngleDeg);
}

float computeEtaMinutes(float distanceMeters, float sogKnots) {
  if (distanceMeters < 0.0f || sogKnots < 0.3f) {
    return -1.0f;
  }
  const float speedKmh = sogKnots * KNOTS_TO_KMH;
  const float distKm   = distanceMeters * 0.001f;
  return (distKm / speedKmh) * 60.0f;
}

void formatDistance(float distanceMeters, char* outBuf, size_t outSize) {
  if (outBuf == nullptr || outSize == 0) {
    return;
  }
  if (distanceMeters < 0.0f) {
    std::snprintf(outBuf, outSize, "--");
  } else if (distanceMeters < 1000.0f) {
    std::snprintf(outBuf, outSize, "%.0f m", distanceMeters);
  } else if (distanceMeters < 10000.0f) {
    std::snprintf(outBuf, outSize, "%.1f km", distanceMeters * 0.001f);
  } else {
    std::snprintf(outBuf, outSize, "%.0f km", distanceMeters * 0.001f);
  }
}

const char* headingToCardinal8(float deg) {
  static const char* const kDirs[8] = {"N", "NE", "E", "SE", "S", "SW", "W", "NW"};
  const float wrapped = wrap360(deg);
  const int idx = static_cast<int>((wrapped + 22.5f) / 45.0f) & 7;
  return kDirs[idx];
}

}  // namespace NavMath

#ifdef ARDUINO

#include <Wire.h>

static uint8_t daysInMonth(uint16_t y, uint8_t m) {
  static const uint8_t kDays[12] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
  if (m == 2) {
    const bool leap = ((y % 4 == 0) && (y % 100 != 0)) || (y % 400 == 0);
    return leap ? 29 : 28;
  }
  return (m >= 1 && m <= 12) ? kDays[m - 1] : 30;
}

bool NavEngine::probeAndInitMlx() {
  static constexpr uint8_t kMlxAddrs[] = {0x0C, 0x0D, 0x0E, 0x0F, 0x18, 0x19, 0x1A, 0x1B};
  for (uint8_t addr : kMlxAddrs) {
    Wire.beginTransmission(addr);
    if (Wire.endTransmission() == 0 && _mlx.begin_I2C(addr, &Wire)) {
      _mlx.setGain(MLX90393_GAIN_1X);
      _mlx.setResolution(MLX90393_X, MLX90393_RES_17);
      _mlx.setResolution(MLX90393_Y, MLX90393_RES_17);
      _mlx.setResolution(MLX90393_Z, MLX90393_RES_17);
      _mlx.setOversampling(MLX90393_OSR_3);
      _mlx.setFilter(MLX90393_FILTER_5);
      _compass.i2cAddr     = addr;
      _compass.sensorReady = true;
      return true;
    }
  }
  _compass.i2cAddr     = 0x00;
  _compass.sensorReady = false;
  return false;
}

bool NavEngine::begin() {
  // 1. Initialize Hardware UART2 for u-blox NEO-6M / NEO-M10N GNSS
  Serial2.begin(GPS_BAUD, SERIAL_8N1, PIN_GPS_RX, PIN_GPS_TX);

  // 2. Initialize Hardware I2C for SmartElex MLX90393
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  Wire.setClock(100000);
  probeAndInitMlx();

  loadCalibrationFromNvs();
  _lastMagPollMs  = millis();
  _lastMlxProbeMs = _lastMagPollMs;

  Serial.printf("[NavEngine] UART2 GPS (%lu bps) OK | MLX90393 (0x%02X): %s | Calibrated: %s\n",
                static_cast<unsigned long>(GPS_BAUD),
                _compass.i2cAddr,
                _compass.sensorReady ? "READY" : "NOT FOUND",
                _compass.calibrated ? "YES" : "NO");
  return _compass.sensorReady;
}

void NavEngine::update() {
  pollGps();
  pollCompass();
}

void NavEngine::pollGps() {
  while (Serial2.available() > 0) {
    const char ch = static_cast<char>(Serial2.read());
    _tinyGps.encode(ch);
  }
  _gpsChars = _tinyGps.charsProcessed();

  const uint32_t now = millis();
  if (_tinyGps.location.isUpdated() && _tinyGps.location.isValid()) {
    const double newLat = _tinyGps.location.lat();
    const double newLon = _tinyGps.location.lng();
    bool rejectSpike = false;

    if (_prevValidMs > 0) {
      const uint32_t dtMs = now - _prevValidMs;
      if (dtMs > 0 && dtMs <= 2500UL) {
        const double jumpM = NavMath::haversineDistanceMeters(_prevValidLat, _prevValidLon, newLat, newLon);
        if (jumpM > 250.0) {
          _gps.positionJump = true;
          if (_jumpStreak < 2) {
            ++_jumpStreak;
            rejectSpike = true;
          } else {
            _jumpStreak = 0; // Accept sustained new coordinate after consecutive confirmation
          }
        } else {
          _jumpStreak       = 0;
          _gps.positionJump = false;
        }
      } else {
        _jumpStreak       = 0;
        _gps.positionJump = false;
      }
    }

    if (!rejectSpike) {
      _gps.valid        = true;
      _gps.latitude     = newLat;
      _gps.longitude    = newLon;
      _gps.lastUpdateMs = now;
      _gps.ageMs        = 0;
      _prevValidLat     = newLat;
      _prevValidLon     = newLon;
      _prevValidMs      = now;
    }
  } else if (_gps.valid) {
    _gps.ageMs = now - _gps.lastUpdateMs;
    if (_gps.ageMs > 10000UL) {
      _gps.valid = false;  // Stale GNSS fix (>10 s without valid sentence)
    }
  } else if (_gps.lastUpdateMs > 0) {
    _gps.ageMs = now - _gps.lastUpdateMs;
  }

  if (_tinyGps.altitude.isValid()) {
    _gps.altitudeM     = static_cast<float>(_tinyGps.altitude.meters());
    _gps.altitudeValid = true;
  }
  if (_tinyGps.satellites.isValid()) {
    _gps.satellites = static_cast<uint8_t>(_tinyGps.satellites.value());
  }
  if (_tinyGps.hdop.isValid()) {
    _gps.hdop         = static_cast<float>(_tinyGps.hdop.hdop());
    _gps.hdopDegraded = (_gps.hdop > _maxHdopWarn);
  }
  if (_tinyGps.speed.isValid()) {
    _gps.sogKnots = static_cast<float>(_tinyGps.speed.knots());
  }
  if (_tinyGps.course.isValid()) {
    _gps.cogDeg = static_cast<float>(_tinyGps.course.deg());
  }

  if (_tinyGps.time.isValid() && _tinyGps.date.isValid() && _tinyGps.date.year() >= 2024) {
    applyUtcToIst(_tinyGps.date.year(),
                  _tinyGps.date.month(),
                  _tinyGps.date.day(),
                  _tinyGps.time.hour(),
                  _tinyGps.time.minute(),
                  _tinyGps.time.second());
    _gps.timeValid = true;
  }
}

void NavEngine::pollCompass() {
  const uint32_t now = millis();
  if (now - _lastMagPollMs < 35) {  // ~28 Hz sample rate fits MLX90393 OSR3 conversion window
    return;
  }
  _lastMagPollMs = now;

  // Periodic I2C probe if disconnected on boot
  if (!_compass.sensorReady) {
    if ((now - _lastMlxProbeMs) >= 2000UL) {
      _lastMlxProbeMs = now;
      probeAndInitMlx();
    }
    if (!_compass.sensorReady) {
      // Fallback to GPS Course Over Ground when moving >= 1.5 knots
      if (_gps.valid && _gps.sogKnots >= 1.5f) {
        _compass.trueHeading     = NavMath::wrap360(_gps.cogDeg);
        _compass.magneticHeading = NavMath::wrap360(_compass.trueHeading - _declinationDeg);
      }
      return;
    }
  }

  float rx = 0.0f, ry = 0.0f, rz = 0.0f;
  if (!_mlx.readData(&rx, &ry, &rz)) {
    _compass.sensorReady = false;
    return;
  }

  _compass.rawX = static_cast<int16_t>(std::lround(rx));
  _compass.rawY = static_cast<int16_t>(std::lround(ry));
  _compass.rawZ = static_cast<int16_t>(std::lround(rz));

  // Active 10-second figure-eight calibration collection
  if (_compass.calibrating) {
    if (rx < _minX) _minX = rx;
    if (rx > _maxX) _maxX = rx;
    if (ry < _minY) _minY = ry;
    if (ry > _maxY) _maxY = ry;
    if (rz < _minZ) _minZ = rz;
    if (rz > _maxZ) _maxZ = rz;

    const uint32_t elapsed = now - _calStartMs;
    _compass.calProgressPct = static_cast<uint8_t>(min<uint32_t>(100, (elapsed * 100UL) / COMPASS_CAL_DURATION_MS));
    if (elapsed >= COMPASS_CAL_DURATION_MS) {
      _compass.calibrating    = false;
      _compass.calProgressPct = 100;
      _compass.calibrated     = ((_maxX - _minX) > 4.0f && (_maxY - _minY) > 4.0f);
      saveCalibrationToNvs();
      _filterSeeded = false;
    }
  }

  // Apply hard-iron center offset and soft-iron axis span scaling (uT)
  const float offX  = 0.5f * (_maxX + _minX);
  const float offY  = 0.5f * (_maxY + _minY);
  const float spanX = max(2.0f, 0.5f * (_maxX - _minX));
  const float spanY = max(2.0f, 0.5f * (_maxY - _minY));

  const float calX = (rx - offX) / spanX;
  const float calY = (ry - offY) / spanY;

  const float magRad     = atan2f(calY, calX);
  const float magDeg     = NavMath::wrap360(magRad * (180.0f / static_cast<float>(M_PI)));
  const float rawTrueDeg = NavMath::wrap360(magDeg + _declinationDeg);

  // Circular sin/cos exponential smoothing to prevent 359° -> 0° needle jump
  const float rad = rawTrueDeg * (static_cast<float>(M_PI) / 180.0f);
  const float s   = sinf(rad);
  const float c   = cosf(rad);
  constexpr float kAlpha = 0.25f;
  if (!_filterSeeded) {
    _sinAvg = s;
    _cosAvg = c;
    _filterSeeded = true;
  } else {
    _sinAvg = (1.0f - kAlpha) * _sinAvg + kAlpha * s;
    _cosAvg = (1.0f - kAlpha) * _cosAvg + kAlpha * c;
  }

  const float smoothTrue = NavMath::wrap360(atan2f(_sinAvg, _cosAvg) * (180.0f / static_cast<float>(M_PI)));
  _compass.trueHeading     = smoothTrue;
  _compass.magneticHeading = NavMath::wrap360(smoothTrue - _declinationDeg);
}

void NavEngine::startCompassCalibration() {
  if (!_compass.sensorReady) {
    probeAndInitMlx();
  }
  float rx = 0.0f, ry = 0.0f, rz = 0.0f;
  if (_compass.sensorReady && _mlx.readData(&rx, &ry, &rz)) {
    _minX = _maxX = rx;
    _minY = _maxY = ry;
    _minZ = _maxZ = rz;
  } else {
    _minX = _minY = _minZ =  1e6f;
    _maxX = _maxY = _maxZ = -1e6f;
  }
  _calStartMs             = millis();
  _compass.calibrating    = true;
  _compass.calProgressPct = 0;
}

void NavEngine::cancelCompassCalibration() {
  _compass.calibrating = false;
  loadCalibrationFromNvs();
}

void NavEngine::loadCalibrationFromNvs() {
  if (!_prefs.begin(NVS_MAG_NAMESPACE, true)) {
    return;
  }
  _compass.calibrated = _prefs.getBool("valid", false);
  if (_compass.calibrated) {
    _minX = _prefs.getFloat("minX", -45.0f);
    _maxX = _prefs.getFloat("maxX", 45.0f);
    _minY = _prefs.getFloat("minY", -45.0f);
    _maxY = _prefs.getFloat("maxY", 45.0f);
    _minZ = _prefs.getFloat("minZ", -45.0f);
    _maxZ = _prefs.getFloat("maxZ", 45.0f);
  }
  _prefs.end();
}

void NavEngine::saveCalibrationToNvs() {
  if (!_prefs.begin(NVS_MAG_NAMESPACE, false)) {
    return;
  }
  _prefs.putBool("valid", _compass.calibrated);
  _prefs.putFloat("minX", _minX);
  _prefs.putFloat("maxX", _maxX);
  _prefs.putFloat("minY", _minY);
  _prefs.putFloat("maxY", _maxY);
  _prefs.putFloat("minZ", _minZ);
  _prefs.putFloat("maxZ", _maxZ);
  _prefs.end();
  Serial.printf("[NavEngine] Saved MLX90393 NVS cal X[%.1f..%.1f] Y[%.1f..%.1f] Z[%.1f..%.1f]\n",
                _minX, _maxX, _minY, _maxY, _minZ, _maxZ);
}

void NavEngine::applyUtcToIst(uint16_t utcY, uint8_t utcM, uint8_t utcD, uint8_t utcH, uint8_t utcMin, uint8_t utcS) {
  int totalMin = static_cast<int>(utcH) * 60 + static_cast<int>(utcMin) + IST_OFFSET_MINUTES;
  uint16_t y = utcY;
  uint8_t  m = utcM;
  uint8_t  d = utcD;

  if (totalMin >= 1440) {
    totalMin -= 1440;
    ++d;
    if (d > daysInMonth(y, m)) {
      d = 1;
      ++m;
      if (m > 12) {
        m = 1;
        ++y;
      }
    }
  }
  _gps.utcHour   = utcH;
  _gps.utcMinute = utcMin;
  _gps.utcSecond = utcS;
  _gps.year      = y;
  _gps.month     = m;
  _gps.day       = d;
  _gps.hourIst   = static_cast<uint8_t>(totalMin / 60);
  _gps.minuteIst = static_cast<uint8_t>(totalMin % 60);
  _gps.secondIst = utcS;
}

NavSolution NavEngine::computeNavSolution(const Spot& target) const {
  NavSolution sol;
  if (target.latitude == 0.0 && target.longitude == 0.0) {
    return sol;
  }
  sol.valid = true;

  // Uses live GNSS fix when locked, or fallback Mumbai/Alibaug reference position indoors
  const double curLat = _gps.latitude;
  const double curLon = _gps.longitude;

  sol.distanceMeters = static_cast<float>(
      NavMath::haversineDistanceMeters(curLat, curLon, target.latitude, target.longitude));
  sol.trueBearingDeg = NavMath::computeTrueBearingDeg(curLat, curLon, target.latitude, target.longitude);
  sol.relativeSteeringDeg = NavMath::computeRelativeSteeringDeg(sol.trueBearingDeg, _compass.trueHeading);

  float crabDeg = 0.0f;
  sol.driftCompensatedHeading = NavMath::computeDriftCompensatedHeading(
      sol.trueBearingDeg,
      _gps.sogKnots,
      target.current.speedKnots,
      target.current.dirDeg,
      crabDeg);
  sol.currentDriftAngleDeg     = crabDeg;
  sol.driftCompensatedSteerDeg = NavMath::computeRelativeSteeringDeg(sol.driftCompensatedHeading, _compass.trueHeading);
  sol.etaMinutes               = NavMath::computeEtaMinutes(sol.distanceMeters, _gps.sogKnots);
  return sol;
}

#endif
