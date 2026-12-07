// Host C++17 unit test suite for MatsyaAI NavMath (`src/nav_engine.cpp` without Arduino HAL).
#include "../src/nav_engine.cpp"

#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>

static bool nearVal(double a, double b, double eps) {
  return std::fabs(a - b) <= eps;
}

int main() {
  // 1. Angle wrapping
  assert(nearVal(NavMath::wrap360(-30.0f), 330.0, 1e-3));
  assert(nearVal(NavMath::wrap360(725.5f), 5.5, 1e-3));
  assert(nearVal(NavMath::wrap180(350.0f), -10.0, 1e-3));
  assert(nearVal(NavMath::wrap180(-190.0f), 170.0, 1e-3));

  // 2. Haversine distance (Mumbai Gateway -> Alibaug Outer Shelf ~ 33.4 km)
  const double distM = NavMath::haversineDistanceMeters(18.9220, 72.8347, 18.6250, 72.6250);
  assert(distM > 38000.0 && distM < 41500.0);

  // Zero distance
  assert(nearVal(NavMath::haversineDistanceMeters(18.625, 72.625, 18.625, 72.625), 0.0, 1e-4));

  // 3. True bearing cardinal checks
  const float brgNorth = NavMath::computeTrueBearingDeg(18.0, 72.5, 19.0, 72.5);
  assert(nearVal(brgNorth, 0.0, 0.05));
  const float brgEast = NavMath::computeTrueBearingDeg(18.0, 72.5, 18.0, 73.5);
  assert(nearVal(brgEast, 90.0, 0.3));
  const float brgSouth = NavMath::computeTrueBearingDeg(19.0, 72.5, 18.0, 72.5);
  assert(nearVal(brgSouth, 180.0, 0.05));

  // 4. Relative bow steering wraparound across 0/360 boundary
  assert(nearVal(NavMath::computeRelativeSteeringDeg(10.0f, 350.0f), 20.0, 1e-3));
  assert(nearVal(NavMath::computeRelativeSteeringDeg(350.0f, 10.0f), -20.0, 1e-3));

  // 5. Maritime current-triangle drift compensation
  // Sailing North (0 deg) at 6.0 kt across an Eastward current (90 deg) of 1.5 kt -> crab = -14.48 deg -> steer ~345.5 deg
  float crab = 0.0f;
  const float steerHdg = NavMath::computeDriftCompensatedHeading(0.0f, 6.0f, 1.5f, 90.0f, crab);
  assert(nearVal(crab, -14.4775, 0.05));
  assert(nearVal(steerHdg, 345.5225, 0.05));

  // Head/following current produces ~0 crab angle
  float crabFollow = 99.0f;
  const float hFollow = NavMath::computeDriftCompensatedHeading(225.0f, 6.0f, 1.5f, 225.0f, crabFollow);
  assert(nearVal(crabFollow, 0.0, 0.05));
  assert(nearVal(hFollow, 225.0, 0.05));

  // 6. ETA & distance formatting
  const float etaMin = NavMath::computeEtaMinutes(1852.0f, 6.0f);  // 1 NM at 6 kt = 10 min
  assert(nearVal(etaMin, 10.0, 0.05));
  assert(NavMath::computeEtaMinutes(1000.0f, 0.1f) < 0.0f);  // stationary fallback

  char dBuf[24];
  NavMath::formatDistance(640.0f, dBuf, sizeof(dBuf));
  assert(std::strcmp(dBuf, "640 m") == 0);
  NavMath::formatDistance(4250.0f, dBuf, sizeof(dBuf));
  assert(std::strcmp(dBuf, "4.3 km") == 0);

  // 7. 8-point cardinal labels
  assert(std::strcmp(NavMath::headingToCardinal8(0.0f), "N") == 0);
  assert(std::strcmp(NavMath::headingToCardinal8(225.0f), "SW") == 0);
  assert(std::strcmp(NavMath::headingToCardinal8(358.0f), "N") == 0);

  std::printf("ALL NavMath HOST TESTS PASSED (dist=%.1fm, steerHdg=%.2f deg, crab=%.2f deg)\n",
              distM, steerHdg, crab);
  return 0;
}
