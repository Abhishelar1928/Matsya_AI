#include "settings_store.h"

#include <cstring>

#ifdef ARDUINO
#include <Preferences.h>
#endif

namespace {
void safeCopy(char* dst, size_t dstLen, const char* src) {
  if (!dst || dstLen == 0) return;
  if (!src) {
    dst[0] = '\0';
    return;
  }
  std::strncpy(dst, src, dstLen - 1);
  dst[dstLen - 1] = '\0';
}
}  // namespace

MarineSettings::MarineSettings() {
  resetDefaults();
}

void MarineSettings::resetDefaults() {
  theme             = 1;  // MATSYA_THEME_DARK (NIGHT)
  unitsNm           = false;
  speedKmh          = false;
  magDeclinationDeg = MAG_DECLINATION_DEG;

  showGrid      = true;
  showPfz       = true;
  showLanding   = true;
  showBathy     = true;
  showMpa       = true;
  showTrack     = true;
  showWaypoints = true;
  showBoat      = true;

  autoSyncEnabled = false;
  syncRetryMin    = 30;
  maxWaveM        = 2.2f;
  maxWindKnots    = 22.0f;
  minCoastWarnKm  = 0.6f;
  maxHdopWarn     = 3.5f;
  gpsStaleSec     = 15;
  anchorRadiusM   = 50.0f;

  safeCopy(wifiSsid, sizeof(wifiSsid), MATSYA_WIFI_SSID);
  safeCopy(wifiPass, sizeof(wifiPass), MATSYA_WIFI_PASS);
  safeCopy(syncUrl,  sizeof(syncUrl),  MATSYA_SYNC_URL);
}

#ifdef ARDUINO

static constexpr const char* kCfgNs = "matsya_cfg";
static constexpr uint8_t     kCfgSchemaVer = 2;

bool SettingsStore::load(MarineSettings& out) {
  out.resetDefaults();
  Preferences prefs;
  if (!prefs.begin(kCfgNs, true)) {
    return false;
  }

  const uint8_t ver = prefs.getUChar("cfg_ver", 1);
  out.theme             = prefs.getUChar("theme", out.theme) % 3;
  out.unitsNm           = prefs.getBool("units_nm", out.unitsNm);
  out.speedKmh          = prefs.getBool("spd_kmh", out.speedKmh);
  out.magDeclinationDeg = prefs.getFloat("mag_decl", out.magDeclinationDeg);

  out.showGrid      = prefs.getBool("lyr_grid", out.showGrid);
  out.showPfz       = prefs.getBool("lyr_pfz", out.showPfz);
  out.showLanding   = prefs.getBool("lyr_land", out.showLanding);
  out.showBathy     = prefs.getBool("lyr_bathy", out.showBathy);
  out.showMpa       = prefs.getBool("lyr_mpa", out.showMpa);
  out.showTrack     = prefs.getBool("lyr_trk", out.showTrack);
  out.showWaypoints = prefs.getBool("lyr_wpt", out.showWaypoints);
  out.showBoat      = prefs.getBool("lyr_boat", out.showBoat);

  out.autoSyncEnabled = prefs.getBool("auto_sync", out.autoSyncEnabled);
  out.syncRetryMin    = prefs.getUShort("sync_min", out.syncRetryMin);
  out.maxWaveM        = prefs.getFloat("w_wave", out.maxWaveM);
  out.maxWindKnots    = prefs.getFloat("w_wind", out.maxWindKnots);
  out.minCoastWarnKm  = prefs.getFloat("w_coast", out.minCoastWarnKm);
  out.maxHdopWarn     = prefs.getFloat("w_hdop", out.maxHdopWarn);
  out.gpsStaleSec     = prefs.getUShort("w_gps_s", out.gpsStaleSec);
  out.anchorRadiusM   = prefs.getFloat("anc_rad", out.anchorRadiusM);

  String sSsid = prefs.getString("w_ssid", out.wifiSsid);
  String sPass = prefs.getString("w_pass", out.wifiPass);
  String sUrl  = prefs.getString("sync_url", out.syncUrl);
  if (!sSsid.isEmpty()) safeCopy(out.wifiSsid, sizeof(out.wifiSsid), sSsid.c_str());
  if (!sPass.isEmpty()) safeCopy(out.wifiPass, sizeof(out.wifiPass), sPass.c_str());
  if (!sUrl.isEmpty())  safeCopy(out.syncUrl,  sizeof(out.syncUrl),  sUrl.c_str());

  prefs.end();
  if (ver < kCfgSchemaVer) {
    out.theme = 1;  // Migrate existing NVS devices cleanly to Dark Mode
    SettingsStore::save(out);
  }
  return true;
}

bool SettingsStore::save(const MarineSettings& in) {
  Preferences prefs;
  if (!prefs.begin(kCfgNs, false)) {
    return false;
  }

  prefs.putUChar("cfg_ver", kCfgSchemaVer);
  prefs.putUChar("theme", in.theme % 3);
  prefs.putBool("units_nm", in.unitsNm);
  prefs.putBool("spd_kmh", in.speedKmh);
  prefs.putFloat("mag_decl", in.magDeclinationDeg);

  prefs.putBool("lyr_grid", in.showGrid);
  prefs.putBool("lyr_pfz", in.showPfz);
  prefs.putBool("lyr_land", in.showLanding);
  prefs.putBool("lyr_bathy", in.showBathy);
  prefs.putBool("lyr_mpa", in.showMpa);
  prefs.putBool("lyr_trk", in.showTrack);
  prefs.putBool("lyr_wpt", in.showWaypoints);
  prefs.putBool("lyr_boat", in.showBoat);

  prefs.putBool("auto_sync", in.autoSyncEnabled);
  prefs.putUShort("sync_min", in.syncRetryMin);
  prefs.putFloat("w_wave", in.maxWaveM);
  prefs.putFloat("w_wind", in.maxWindKnots);
  prefs.putFloat("w_coast", in.minCoastWarnKm);
  prefs.putFloat("w_hdop", in.maxHdopWarn);
  prefs.putUShort("w_gps_s", in.gpsStaleSec);
  prefs.putFloat("anc_rad", in.anchorRadiusM);

  prefs.putString("w_ssid", in.wifiSsid);
  prefs.putString("w_pass", in.wifiPass);
  prefs.putString("sync_url", in.syncUrl);

  prefs.end();
  return true;
}

#else
bool SettingsStore::load(MarineSettings& out) {
  out.resetDefaults();
  return true;
}
bool SettingsStore::save(const MarineSettings&) {
  return true;
}
#endif
