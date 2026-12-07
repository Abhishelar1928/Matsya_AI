#include "data_sync.h"

#ifdef ARDUINO

#include "nav_engine.h"

#include <ArduinoJson.h>
#include <HTTPClient.h>
#include <SD.h>
#include <SPI.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <cctype>
#include <cstdio>
#include <cstring>
#include <new>

namespace {

// RAII guarantee that Wi-Fi & Bluetooth radios ALWAYS shut down to protect battery at sea
struct WifiRadioOffGuard {
  ~WifiRadioOffGuard() {
    WiFi.disconnect(true, true);
    WiFi.mode(WIFI_OFF);
    btStop();
  }
};

void copyStr(char* dst, size_t dstSize, const char* src) {
  if (dst == nullptr || dstSize == 0) {
    return;
  }
  if (src == nullptr) {
    dst[0] = '\0';
    return;
  }
  std::strncpy(dst, src, dstSize - 1);
  dst[dstSize - 1] = '\0';
}

bool validMahaCoord(double lat, double lon) {
  return (lat >= 14.5 && lat <= 21.5 && lon >= 70.0 && lon <= 75.5);
}

}  // namespace

bool DataSyncManager::ensureSdMounted() {
  SpiBusGuard guard(SPI_DEV_SD);
  if (!guard.acquired()) {
    return false;
  }
  if (_sdReady) {
    return true;
  }
  SPI.begin(PIN_SPI_SCK, PIN_SPI_MISO, PIN_SPI_MOSI, PIN_SD_CS);
  _sdReady = SD.begin(PIN_SD_CS, SPI, SD_SPI_FREQ_HZ);
  return _sdReady;
}

bool DataSyncManager::begin(MarineBundle& outBundle) {
  if (_syncMtx == nullptr) {
    _syncMtx = xSemaphoreCreateMutex();
  }

  const bool mounted = ensureSdMounted();
  Serial.printf("[DataSync] SD Card (CS=%u @ %lu Hz): %s\n",
                PIN_SD_CS,
                static_cast<unsigned long>(SD_SPI_FREQ_HZ),
                mounted ? "MOUNTED" : "MISSING");

  if (mounted && loadFromSD(outBundle)) {
    outBundle.fromSd = true;
    Serial.printf("[DataSync] Loaded cached bundle %s (%u cells, %u spots, %lu B)\n",
                  SD_BUNDLE_PATH,
                  static_cast<unsigned>(gMarineStore.cellCount),
                  static_cast<unsigned>(outBundle.spotCount),
                  static_cast<unsigned long>(outBundle.bundleBytes));
    return true;
  }

  loadBuiltInFallback(outBundle);
  Serial.printf("[DataSync] Using offline fallback (%u cells, %u spots)\n",
                static_cast<unsigned>(gMarineStore.cellCount),
                static_cast<unsigned>(outBundle.spotCount));
  return false;
}

bool DataSyncManager::loadFromSD(MarineBundle& outBundle) {
  if (!ensureSdMounted()) {
    return false;
  }

  String payload;
  {
    SpiBusGuard guard(SPI_DEV_SD);
    if (!guard.acquired()) {
      return false;
    }
    if (!SD.exists(SD_BUNDLE_PATH)) {
      return false;
    }
    File file = SD.open(SD_BUNDLE_PATH, FILE_READ);
    if (!file) {
      return false;
    }
    const size_t fsize = file.size();
    if (fsize == 0 || fsize > 65536) {
      file.close();
      return false;
    }
    payload.reserve(fsize + 1);
    payload = file.readString();
    file.close();
  }

  if (payload.isEmpty()) {
    return false;
  }

  RuntimePhase4Cell* tmpCells = new (std::nothrow) RuntimePhase4Cell[MAX_RUNTIME_CELLS];
  RuntimePfzPoint*   tmpPfz   = new (std::nothrow) RuntimePfzPoint[MAX_RUNTIME_PFZ];
  uint8_t cellCnt = 0;
  uint8_t pfzCnt  = 0;

  const bool ok = parseBundleJson(payload.c_str(), payload.length(), outBundle, tmpCells, &cellCnt, tmpPfz, &pfzCnt);
  if (ok) {
    outBundle.fromSd = true;
    if (tmpCells && cellCnt > 0) {
      std::memcpy(gMarineStore.cells, tmpCells, static_cast<size_t>(cellCnt) * sizeof(RuntimePhase4Cell));
      gMarineStore.cellCount = cellCnt;
    }
    if (tmpPfz && pfzCnt > 0) {
      std::memcpy(gMarineStore.pfzPoints, tmpPfz, static_cast<size_t>(pfzCnt) * sizeof(RuntimePfzPoint));
      gMarineStore.pfzCount = pfzCnt;
    }
  }
  delete[] tmpCells;
  delete[] tmpPfz;
  return ok;
}

bool DataSyncManager::parseBundleJson(
    const char* jsonBuf,
    size_t len,
    MarineBundle& outBundle,
    RuntimePhase4Cell* outCells,
    uint8_t* outCellCount,
    RuntimePfzPoint* outPfz,
    uint8_t* outPfzCount) {
  if (jsonBuf == nullptr || len == 0 || len > 65536) {
    return false;
  }

  JsonDocument doc;
  const DeserializationError err = deserializeJson(doc, jsonBuf, len);
  if (err) {
    Serial.printf("[DataSync] JSON parse error: %s\n", err.c_str());
    return false;
  }

  const char* schemaVer = doc["schema_version"] | "1.0";
  if (std::strcmp(schemaVer, "1.0") != 0 && std::strcmp(schemaVer, "2.0") != 0) {
    Serial.printf("[DataSync] Unsupported schema_version: %s\n", schemaVer);
    return false;
  }

  MarineBundle parsed;
  parsed.loaded      = true;
  parsed.bundleBytes = static_cast<uint32_t>(len);
  copyStr(parsed.schemaVersion, sizeof(parsed.schemaVersion), schemaVer);
  copyStr(parsed.generatedAt, sizeof(parsed.generatedAt), doc["generated_at"] | "CACHED");
  copyStr(parsed.region, sizeof(parsed.region), doc["region"] | "Maharashtra Coast");
  copyStr(parsed.source, sizeof(parsed.source), doc["source"] | "MatsyaAI");

  JsonObjectConst cond = doc["conditions"].as<JsonObjectConst>();
  if (!cond.isNull()) {
    parsed.conditions.hasLiveWave    = cond["has_live_wave"] | false;
    parsed.conditions.hasLiveWind    = cond["has_live_wind"] | false;
    parsed.conditions.hasLiveSst     = cond["has_live_sst"] | false;
    parsed.conditions.hasLiveCurrent = cond["has_live_current"] | false;
    parsed.conditions.isStale        = cond["is_stale"] | !(parsed.conditions.hasLiveWave || parsed.conditions.hasLiveWind);

    parsed.conditions.sstC           = cond["sst_c"] | 0.0f;
    parsed.conditions.thermalFront   = cond["thermal_front"] | false;
    parsed.conditions.current.speedKnots = cond["current_knots"] | 0.0f;
    parsed.conditions.current.dirDeg     = cond["current_dir_deg"] | 0.0f;
    copyStr(parsed.conditions.current.cardinal,
            sizeof(parsed.conditions.current.cardinal),
            cond["current_dir_cardinal"] | "--");
    parsed.conditions.waveHeightM    = cond["wave_height_m"] | 0.0f;
    parsed.conditions.wavePeriodS    = cond["wave_period_s"] | 0.0f;
    parsed.conditions.windSpeedKnots = cond["wind_knots"] | 0.0f;
    copyStr(parsed.conditions.windDir, sizeof(parsed.conditions.windDir), cond["wind_dir_cardinal"] | "--");
    copyStr(parsed.conditions.tideState, sizeof(parsed.conditions.tideState), cond["tide_state"] | "UNAVAILABLE");
    copyStr(parsed.conditions.optimalWindow, sizeof(parsed.conditions.optimalWindow), cond["optimal_window"] | "UNAVAILABLE");
    copyStr(parsed.conditions.safetyStatus, sizeof(parsed.conditions.safetyStatus), cond["safety_status"] | "NO_WARN_DATA");
    copyStr(parsed.conditions.forecastTime, sizeof(parsed.conditions.forecastTime), cond["forecast_time"] | "UNAVAILABLE");
    copyStr(parsed.conditions.validUntil, sizeof(parsed.conditions.validUntil), cond["valid_until"] | "UNAVAILABLE");
    copyStr(parsed.conditions.sunriseIst, sizeof(parsed.conditions.sunriseIst), cond["sunrise_ist"] | "UNAVAILABLE");
    copyStr(parsed.conditions.sunsetIst, sizeof(parsed.conditions.sunsetIst), cond["sunset_ist"] | "UNAVAILABLE");
    copyStr(parsed.conditions.advisorySource, sizeof(parsed.conditions.advisorySource), cond["advisory_source"] | "NONE");

    static const char* const kDefDist[5] = { "Palghar", "Mumbai", "Raigad", "Ratnagiri", "Sindhudurg" };
    for (int i = 0; i < 5; ++i) {
      copyStr(parsed.conditions.districts[i].name, sizeof(parsed.conditions.districts[i].name), kDefDist[i]);
      parsed.conditions.districts[i].waveM   = 0.0f;
      parsed.conditions.districts[i].windKmh = 0.0f;
      parsed.conditions.districts[i].valid   = false;
    }
    JsonArrayConst distArr = cond["districts"].as<JsonArrayConst>();
    if (!distArr.isNull()) {
      int di = 0;
      for (JsonObjectConst dObj : distArr) {
        if (di >= 5) break;
        copyStr(parsed.conditions.districts[di].name, sizeof(parsed.conditions.districts[di].name), dObj["name"] | kDefDist[di]);
        parsed.conditions.districts[di].waveM   = dObj["wave_m"] | 0.0f;
        parsed.conditions.districts[di].windKmh = dObj["wind_kmh"] | 0.0f;
        parsed.conditions.districts[di].valid   = dObj["valid"] | false;
        ++di;
      }
    }
  }

  // Parse v2.0 Phase 4 cells array
  uint8_t validCells = 0;
  JsonArrayConst cellsArr = doc["cells"].as<JsonArrayConst>();
  if (!cellsArr.isNull() && outCells != nullptr && outCellCount != nullptr) {
    for (JsonObjectConst item : cellsArr) {
      if (validCells >= MAX_RUNTIME_CELLS) break;
      const double lat = item["lat"] | 0.0;
      const double lon = item["lon"] | 0.0;
      if (!validMahaCoord(lat, lon)) continue;

      RuntimePhase4Cell& c = outCells[validCells];
      c.lat              = static_cast<float>(lat);
      c.lon              = static_cast<float>(lon);
      c.probTenths       = static_cast<uint16_t>(constrain(static_cast<int>(item["prob_tenths"] | 0), 0, 1000));
      c.habPct           = static_cast<uint8_t>(constrain(static_cast<int>(item["hab_pct"] | 0), 0, 100));
      c.tier             = static_cast<uint8_t>(constrain(static_cast<int>(item["tier"] | 0), 0, 3));
      c.distKmX10        = static_cast<uint16_t>(constrain(static_cast<int>(item["dist_km_x10"] | 0), 0, 5000));
      c.consistencyYears = static_cast<uint8_t>(constrain(static_cast<int>(item["consistency_years"] | 0), 0, 5));
      ++validCells;
    }
    *outCellCount = validCells;
  }

  // Parse optional PFZ markers array
  uint8_t validPfz = 0;
  JsonArrayConst pfzArr = doc["pfz"].as<JsonArrayConst>();
  if (!pfzArr.isNull() && outPfz != nullptr && outPfzCount != nullptr) {
    for (JsonObjectConst pObj : pfzArr) {
      if (validPfz >= MAX_RUNTIME_PFZ) break;
      const double lat = pObj["lat"] | 0.0;
      const double lon = pObj["lon"] | 0.0;
      if (!validMahaCoord(lat, lon)) continue;
      copyStr(outPfz[validPfz].name, sizeof(outPfz[validPfz].name), pObj["name"] | "PFZ");
      outPfz[validPfz].lat = static_cast<float>(lat);
      outPfz[validPfz].lon = static_cast<float>(lon);
      ++validPfz;
    }
    *outPfzCount = validPfz;
  }

  // Parse backward-compatible spots array
  size_t validSpots = 0;
  JsonArrayConst spotsArr = doc["spots"].as<JsonArrayConst>();
  if (!spotsArr.isNull()) {
    for (JsonObjectConst item : spotsArr) {
      if (validSpots >= MAX_SPOTS) break;
      const double lat = item["lat"] | 0.0;
      const double lon = item["lon"] | 0.0;
      if (!validMahaCoord(lat, lon)) continue;

      Spot& s = parsed.spots[validSpots];
      copyStr(s.id, sizeof(s.id), item["id"] | "Z00");
      copyStr(s.name, sizeof(s.name), item["name"] | "Zone");
      copyStr(s.species, sizeof(s.species), item["species"] | "ACTIVITY");
      s.latitude      = lat;
      s.longitude     = lon;
      s.confidencePct = static_cast<uint8_t>(constrain(static_cast<int>(item["confidence_pct"] | 0), 0, 100));
      s.sstC          = item["sst_c"] | parsed.conditions.sstC;
      s.thermalFront  = item["thermal_front"] | false;
      s.depthM        = item["depth_m"] | 0.0f;
      s.current.speedKnots = item["current_knots"] | parsed.conditions.current.speedKnots;
      s.current.dirDeg     = item["current_dir_deg"] | parsed.conditions.current.dirDeg;
      copyStr(s.current.cardinal,
              sizeof(s.current.cardinal),
              item["current_dir_cardinal"] | parsed.conditions.current.cardinal);
      ++validSpots;
    }
  } else if (validCells > 0 && outCells != nullptr) {
    const uint8_t n = (validCells < 6) ? validCells : 6;
    for (uint8_t i = 0; i < n; ++i) {
      Spot& s = parsed.spots[i];
      std::snprintf(s.id, sizeof(s.id), "C%02u", static_cast<unsigned>(i + 1));
      std::snprintf(s.name, sizeof(s.name), "Cell #%u", static_cast<unsigned>(i + 1));
      copyStr(s.species, sizeof(s.species), "ACTIVITY");
      s.latitude      = outCells[i].lat;
      s.longitude     = outCells[i].lon;
      s.confidencePct = static_cast<uint8_t>(min<int>(100, (outCells[i].probTenths + 5) / 10));
      s.current       = parsed.conditions.current;
      ++validSpots;
    }
  }

  if (validCells == 0 && validSpots == 0) {
    Serial.println("[DataSync] Rejected bundle: no valid coordinates inside Maharashtra bounds");
    return false;
  }

  parsed.spotCount = validSpots;
  outBundle        = parsed;
  return true;
}

bool DataSyncManager::saveAtomicToSD(const uint8_t* data, size_t len) {
  if (data == nullptr || len == 0 || !ensureSdMounted()) {
    return false;
  }

  SpiBusGuard guard(SPI_DEV_SD);
  if (!guard.acquired()) {
    return false;
  }

  if (SD.exists(SD_BUNDLE_TMP_PATH)) {
    SD.remove(SD_BUNDLE_TMP_PATH);
  }

  File tmp = SD.open(SD_BUNDLE_TMP_PATH, FILE_WRITE);
  if (!tmp) {
    Serial.println("[DataSync] Failed to open /marine_data.tmp");
    return false;
  }

  const size_t written = tmp.write(data, len);
  tmp.flush();
  tmp.close();

  if (written != len) {
    SD.remove(SD_BUNDLE_TMP_PATH);
    return false;
  }

  // Re-open temporary file to verify written length and valid JSON leading brace before replacing old cache
  File verify = SD.open(SD_BUNDLE_TMP_PATH, FILE_READ);
  if (!verify) {
    SD.remove(SD_BUNDLE_TMP_PATH);
    return false;
  }
  const size_t verifiedSize = verify.size();
  int firstChar = -1;
  while (verify.available() > 0) {
    int c = verify.read();
    if (!std::isspace(c)) {
      firstChar = c;
      break;
    }
  }
  verify.close();

  if (verifiedSize != len || firstChar != '{') {
    Serial.printf("[DataSync] SD verification failed (size=%u/%u, first=%d)\n",
                  static_cast<unsigned>(verifiedSize),
                  static_cast<unsigned>(len),
                  firstChar);
    SD.remove(SD_BUNDLE_TMP_PATH);
    return false;
  }

  if (SD.exists(SD_BUNDLE_PATH)) {
    SD.remove(SD_BUNDLE_PATH);
  }
  if (!SD.rename(SD_BUNDLE_TMP_PATH, SD_BUNDLE_PATH)) {
    Serial.println("[DataSync] SD.rename(/marine_data.tmp -> /marine_data.json) failed");
    return false;
  }
  return true;
}

void DataSyncManager::setProgressSafe(bool active, bool ok, uint8_t pct, const char* stage, const char* detail) {
  if (_syncMtx && xSemaphoreTake(_syncMtx, pdMS_TO_TICKS(100)) == pdTRUE) {
    _asyncProgress.active  = active;
    _asyncProgress.success = ok;
    _asyncProgress.pct     = pct;
    copyStr(_asyncProgress.stage, sizeof(_asyncProgress.stage), stage);
    copyStr(_asyncProgress.detail, sizeof(_asyncProgress.detail), detail);
    xSemaphoreGive(_syncMtx);
  }
}

void DataSyncManager::emitProgress(
    const SyncProgressCallback& cb,
    bool active,
    bool ok,
    uint8_t pct,
    const char* stage,
    const char* detail) {
  setProgressSafe(active, ok, pct, stage, detail);
  if (!cb) return;
  SyncProgress sp;
  sp.active  = active;
  sp.success = ok;
  sp.pct     = pct;
  copyStr(sp.stage, sizeof(sp.stage), stage);
  copyStr(sp.detail, sizeof(sp.detail), detail);
  cb(sp);
}

bool DataSyncManager::runSyncPipeline(
    const MarineSettings& cfg,
    MarineBundle& outBundle,
    RuntimePhase4Cell* outCells,
    uint8_t* outCellCount,
    RuntimePfzPoint* outPfz,
    uint8_t* outPfzCount,
    const SyncProgressCallback& cb) {
  _lastAttemptMs = millis();

  if (cfg.wifiSsid[0] == '\0') {
    copyStr(_lastError, sizeof(_lastError), "WIFI SSID NOT SET");
    ++_consecutiveFailures;
    emitProgress(cb, false, false, 0, "NO WIFI CONFIG", "Set SSID in NVS/secrets.h");
    return false;
  }

  WifiRadioOffGuard radioGuard; // Unconditionally shuts off Wi-Fi + BT on exit

  emitProgress(cb, true, false, 10, "WIFI INIT", cfg.wifiSsid);
  WiFi.persistent(false);
  WiFi.mode(WIFI_STA);
  WiFi.begin(cfg.wifiSsid, cfg.wifiPass);

  const uint32_t tStart = millis();
  while (WiFi.status() != WL_CONNECTED && (millis() - tStart) < 15000UL) {
    const uint8_t pct = static_cast<uint8_t>(12 + ((millis() - tStart) * 28UL) / 15000UL);
    emitProgress(cb, true, false, pct, "CONNECTING WIFI", cfg.wifiSsid);
    delay(250);
  }

  if (WiFi.status() != WL_CONNECTED) {
    copyStr(_lastError, sizeof(_lastError), "WIFI TIMEOUT");
    ++_consecutiveFailures;
    emitProgress(cb, false, false, 0, "WIFI TIMEOUT", "Check hotspot SSID");
    return false;
  }

  emitProgress(cb, true, false, 48, "HTTP GET BUNDLE", WiFi.localIP().toString().c_str());

  HTTPClient http;
  http.setConnectTimeout(10000);
  http.setTimeout(15000);

  bool began = false;
  WiFiClientSecure secClient;
  if (std::strncmp(cfg.syncUrl, "https://", 8) == 0) {
    bool caLoaded = false;
#ifdef MATSYA_ROOT_CA
    secClient.setCACert(MATSYA_ROOT_CA);
    caLoaded = true;
#endif
    if (!caLoaded && ensureSdMounted()) {
      SpiBusGuard guard(SPI_DEV_SD);
      if (guard.acquired() && SD.exists("/certs/root_ca.pem")) {
        File caFile = SD.open("/certs/root_ca.pem", FILE_READ);
        if (caFile) {
          caLoaded = secClient.loadCACert(caFile, caFile.size());
          caFile.close();
        }
      }
    }
    if (!caLoaded) {
      copyStr(_lastError, sizeof(_lastError), "TLS CA CERT MISSING");
      ++_consecutiveFailures;
      emitProgress(cb, false, false, 0, "TLS CERT MISSING", "Put /certs/root_ca.pem on SD");
      return false;
    }
    began = http.begin(secClient, cfg.syncUrl);
  } else {
    began = http.begin(cfg.syncUrl);
  }

  if (!began) {
    copyStr(_lastError, sizeof(_lastError), "INVALID SYNC URL");
    ++_consecutiveFailures;
    emitProgress(cb, false, false, 0, "HTTP ERROR", "Invalid sync URL");
    return false;
  }

  const int statusCode = http.GET();
  if (statusCode != HTTP_CODE_OK) {
    char msg[40];
    std::snprintf(msg, sizeof(msg), "HTTP status %d", statusCode);
    copyStr(_lastError, sizeof(_lastError), msg);
    ++_consecutiveFailures;
    http.end();
    emitProgress(cb, false, false, 0, "SERVER ERROR", msg);
    return false;
  }

  emitProgress(cb, true, false, 68, "PARSING JSON", "Validating schema & bounds");
  String body = http.getString();
  http.end();

  if (!parseBundleJson(body.c_str(), body.length(), outBundle, outCells, outCellCount, outPfz, outPfzCount)) {
    copyStr(_lastError, sizeof(_lastError), "INVALID BUNDLE JSON");
    ++_consecutiveFailures;
    emitProgress(cb, false, false, 0, "INVALID JSON", "Kept prior cached bundle");
    return false;
  }

  outBundle.fromWifi      = true;
  outBundle.fromSd        = false;
  outBundle.syncedAtEpoch = millis() / 1000UL;

  emitProgress(cb, true, false, 88, "VERIFYING SD", SD_BUNDLE_PATH);
  if (saveAtomicToSD(reinterpret_cast<const uint8_t*>(body.c_str()), body.length())) {
    outBundle.fromSd = true;
  }

  _lastSuccessMs       = millis();
  _consecutiveFailures = 0;
  ++_syncSuccessCount;
  copyStr(_lastError, sizeof(_lastError), "NONE");

  char okDetail[40];
  std::snprintf(okDetail, sizeof(okDetail), "%u cells | WiFi OFF",
                static_cast<unsigned>(outCellCount && *outCellCount > 0 ? *outCellCount : outBundle.spotCount));
  emitProgress(cb, false, true, 100, "SYNC COMPLETE", okDetail);
  return true;
}

bool DataSyncManager::syncOverWifi(MarineBundle& bundle, const SyncProgressCallback& onProgress, const MarineSettings* cfg) {
  MarineSettings localCfg;
  if (cfg != nullptr) localCfg = *cfg;

  RuntimePhase4Cell* tmpCells = new (std::nothrow) RuntimePhase4Cell[MAX_RUNTIME_CELLS];
  RuntimePfzPoint*   tmpPfz   = new (std::nothrow) RuntimePfzPoint[MAX_RUNTIME_PFZ];
  MarineBundle*      cand     = new (std::nothrow) MarineBundle();
  uint8_t cellCnt = 0;
  uint8_t pfzCnt  = 0;
  bool ok = false;

  if (cand != nullptr) {
    ok = runSyncPipeline(localCfg, *cand, tmpCells, &cellCnt, tmpPfz, &pfzCnt, onProgress);
    if (ok) {
      bundle = *cand;
      if (tmpCells && cellCnt > 0) {
        std::memcpy(gMarineStore.cells, tmpCells, static_cast<size_t>(cellCnt) * sizeof(RuntimePhase4Cell));
        gMarineStore.cellCount = cellCnt;
      }
      if (tmpPfz && pfzCnt > 0) {
        std::memcpy(gMarineStore.pfzPoints, tmpPfz, static_cast<size_t>(pfzCnt) * sizeof(RuntimePfzPoint));
        gMarineStore.pfzCount = pfzCnt;
      }
    }
  }
  delete cand;
  delete[] tmpCells;
  delete[] tmpPfz;
  return ok;
}

void DataSyncManager::asyncSyncWorker(void* pvArg) {
  DataSyncManager* self = static_cast<DataSyncManager*>(pvArg);
  if (self != nullptr) {
    MarineBundle*      cand  = new (std::nothrow) MarineBundle();
    RuntimePhase4Cell* cells = new (std::nothrow) RuntimePhase4Cell[MAX_RUNTIME_CELLS];
    RuntimePfzPoint*   pfz   = new (std::nothrow) RuntimePfzPoint[MAX_RUNTIME_PFZ];
    uint8_t cellCnt = 0;
    uint8_t pfzCnt  = 0;

    bool ok = false;
    if (cand != nullptr) {
      ok = self->runSyncPipeline(self->_asyncCfg, *cand, cells, &cellCnt, pfz, &pfzCnt, nullptr);
    }

    if (self->_syncMtx && xSemaphoreTake(self->_syncMtx, pdMS_TO_TICKS(500)) == pdTRUE) {
      if (ok) {
        delete self->_stagedBundle;
        delete[] self->_stagedCells;
        delete[] self->_stagedPfz;
        self->_stagedBundle    = cand;
        self->_stagedCells     = cells;
        self->_stagedCellCount = cellCnt;
        self->_stagedPfz       = pfz;
        self->_stagedPfzCount  = pfzCnt;
      } else {
        delete cand;
        delete[] cells;
        delete[] pfz;
      }
      self->_syncOk          = ok;
      self->_syncResultReady = true;
      self->_syncRunning     = false;
      xSemaphoreGive(self->_syncMtx);
    } else {
      delete cand;
      delete[] cells;
      delete[] pfz;
      self->_syncOk          = false;
      self->_syncResultReady = true;
      self->_syncRunning     = false;
    }
    self->_syncTask = nullptr;
  }
  vTaskDelete(nullptr);
}

bool DataSyncManager::startAsyncSync(const MarineSettings& cfg) {
  if (_syncRunning) {
    return false;
  }
  if (_syncMtx == nullptr) {
    _syncMtx = xSemaphoreCreateMutex();
  }
  _asyncCfg        = cfg;
  _syncRunning     = true;
  _syncResultReady = false;
  _syncOk          = false;
  setProgressSafe(true, false, 5, "STARTING SYNC", cfg.wifiSsid[0] ? cfg.wifiSsid : "Check Wi-Fi SSID");

  const BaseType_t created = xTaskCreatePinnedToCore(
      DataSyncManager::asyncSyncWorker,
      "matsya_sync",
      8192,
      this,
      1,
      &_syncTask,
      0);
  if (created != pdPASS) {
    _syncRunning = false;
    copyStr(_lastError, sizeof(_lastError), "SYNC TASK OOM");
    setProgressSafe(false, false, 0, "TASK OOM", "Low heap");
    return false;
  }
  return true;
}

bool DataSyncManager::pollAsyncSync(MarineBundle& outBundle, SyncProgress& outProgress, bool& outOk) {
  bool completed = false;
  if (_syncMtx && xSemaphoreTake(_syncMtx, 0) == pdTRUE) {
    outProgress = _asyncProgress;
    if (_syncResultReady) {
      _syncResultReady = false;
      completed        = true;
      outOk            = _syncOk;
      if (_syncOk && _stagedBundle != nullptr) {
        outBundle = *_stagedBundle;
        if (_stagedCells != nullptr && _stagedCellCount > 0) {
          std::memcpy(gMarineStore.cells, _stagedCells, static_cast<size_t>(_stagedCellCount) * sizeof(RuntimePhase4Cell));
          gMarineStore.cellCount = _stagedCellCount;
        }
        if (_stagedPfz != nullptr && _stagedPfzCount > 0) {
          std::memcpy(gMarineStore.pfzPoints, _stagedPfz, static_cast<size_t>(_stagedPfzCount) * sizeof(RuntimePfzPoint));
          gMarineStore.pfzCount = _stagedPfzCount;
        }
      }
      delete _stagedBundle;
      delete[] _stagedCells;
      delete[] _stagedPfz;
      _stagedBundle    = nullptr;
      _stagedCells     = nullptr;
      _stagedPfz       = nullptr;
      _stagedCellCount = 0;
      _stagedPfzCount  = 0;
    }
    xSemaphoreGive(_syncMtx);
  }
  return completed;
}

void DataSyncManager::loadBuiltInFallback(MarineBundle& outBundle) {
  MarineBundle b;
  b.loaded      = true;
  b.bundleBytes = 0;
  b.fromSd      = false;
  b.fromWifi    = false;
  copyStr(b.schemaVersion, sizeof(b.schemaVersion), BUNDLE_SCHEMA_VERSION);
  copyStr(b.generatedAt, sizeof(b.generatedAt), "EMBEDDED FALLBACK");
  copyStr(b.region, sizeof(b.region), "Maharashtra Coast");
  copyStr(b.source, sizeof(b.source), "EMBEDDED_OFFLINE");

  // Never fabricate live weather or safety advisories when offline without cache
  b.conditions.hasLiveWave    = false;
  b.conditions.hasLiveWind    = false;
  b.conditions.hasLiveSst     = false;
  b.conditions.hasLiveCurrent = false;
  b.conditions.isStale        = true;
  b.conditions.sstC           = 0.0f;
  b.conditions.thermalFront   = false;
  b.conditions.current.speedKnots = 0.0f;
  b.conditions.current.dirDeg     = 0.0f;
  copyStr(b.conditions.current.cardinal, sizeof(b.conditions.current.cardinal), "--");
  b.conditions.waveHeightM    = 0.0f;
  b.conditions.wavePeriodS    = 0.0f;
  b.conditions.windSpeedKnots = 0.0f;
  copyStr(b.conditions.windDir, sizeof(b.conditions.windDir), "--");
  copyStr(b.conditions.tideState, sizeof(b.conditions.tideState), "UNAVAILABLE");
  copyStr(b.conditions.optimalWindow, sizeof(b.conditions.optimalWindow), "UNAVAILABLE");
  copyStr(b.conditions.safetyStatus, sizeof(b.conditions.safetyStatus), "NO_WARN_DATA");
  copyStr(b.conditions.forecastTime, sizeof(b.conditions.forecastTime), "UNAVAILABLE");
  copyStr(b.conditions.validUntil, sizeof(b.conditions.validUntil), "UNAVAILABLE");
  copyStr(b.conditions.sunriseIst, sizeof(b.conditions.sunriseIst), "UNAVAILABLE");
  copyStr(b.conditions.sunsetIst, sizeof(b.conditions.sunsetIst), "UNAVAILABLE");
  copyStr(b.conditions.advisorySource, sizeof(b.conditions.advisorySource), "OFFLINE_FALLBACK");

  static const char* const kDistricts[5] = { "Palghar", "Mumbai", "Raigad", "Ratnagiri", "Sindhudurg" };
  for (int i = 0; i < 5; ++i) {
    copyStr(b.conditions.districts[i].name, sizeof(b.conditions.districts[i].name), kDistricts[i]);
    b.conditions.districts[i].waveM   = 0.0f;
    b.conditions.districts[i].windKmh = 0.0f;
    b.conditions.districts[i].valid   = false;
  }

  auto makeSpot = [](const char* id, const char* name, const char* species,
                     double lat, double lon, uint8_t conf, float sst,
                     bool front, float depth, float curSpd, float curDir, const char* curCard) {
    Spot s;
    copyStr(s.id, sizeof(s.id), id);
    copyStr(s.name, sizeof(s.name), name);
    copyStr(s.species, sizeof(s.species), species);
    s.latitude      = lat;
    s.longitude     = lon;
    s.confidencePct = conf;
    s.sstC          = sst;
    s.thermalFront  = front;
    s.depthM        = depth;
    s.current.speedKnots = curSpd;
    s.current.dirDeg     = curDir;
    copyStr(s.current.cardinal, sizeof(s.current.cardinal), curCard);
    return s;
  };

  b.spotCount = 6;
  b.spots[0] = makeSpot("Z01", "Alibaug Outer Shelf", "ACTIVITY", 18.625, 72.625, 12, 0.0f, false, 0.0f, 0.0f, 0.0f, "--");
  b.spots[1] = makeSpot("Z02", "Mumbai Prongs Bank",  "ACTIVITY", 18.875, 72.675, 8,  0.0f, false, 0.0f, 0.0f, 0.0f, "--");
  b.spots[2] = makeSpot("Z03", "Murud Janjira Drop",  "ACTIVITY", 18.275, 72.650, 7,  0.0f, false, 0.0f, 0.0f, 0.0f, "--");
  b.spots[3] = makeSpot("Z04", "Ratnagiri Bank W",    "ACTIVITY", 16.950, 72.875, 15, 0.0f, false, 0.0f, 0.0f, 0.0f, "--");
  b.spots[4] = makeSpot("Z05", "Harnai Shelf Edge",   "ACTIVITY", 17.750, 72.625, 8,  0.0f, false, 0.0f, 0.0f, 0.0f, "--");
  b.spots[5] = makeSpot("Z06", "Malvan Reef North",   "ACTIVITY", 16.125, 73.125, 13, 0.0f, false, 0.0f, 0.0f, 0.0f, "--");
  outBundle = b;
}

#endif
