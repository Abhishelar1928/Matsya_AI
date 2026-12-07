#pragma once

#include "config.h"
#include "marine_store.h"
#include "settings_store.h"

#ifdef ARDUINO

#include <functional>

using SyncProgressCallback = std::function<void(const SyncProgress&)>;

class DataSyncManager {
public:
  DataSyncManager() = default;

  /** Initializes FAT32 SD reader (GPIO 5) and loads cached /marine_data.json on boot. */
  bool begin(MarineBundle& outBundle);

  bool isSdReady() const { return _sdReady; }

  /** Reads /marine_data.json from FAT32 microSD under SpiBusGuard(SPI_DEV_SD). */
  bool loadFromSD(MarineBundle& outBundle);

  /** Parses & validates MatsyaAI marine_bundle JSON (schema 1.0 or 2.0) into staged structs. */
  bool parseBundleJson(
      const char* jsonBuf,
      size_t len,
      MarineBundle& outBundle,
      RuntimePhase4Cell* outCells = nullptr,
      uint8_t* outCellCount = nullptr,
      RuntimePfzPoint* outPfz = nullptr,
      uint8_t* outPfzCount = nullptr);

  /** Blocking Harbour Wi-Fi Sync (retained for classic Garmin mode or direct calls). */
  bool syncOverWifi(MarineBundle& bundle, const SyncProgressCallback& onProgress = nullptr, const MarineSettings* cfg = nullptr);

  /** Non-blocking FreeRTOS background Harbour Wi-Fi Sync (zero UI/sensor stall). */
  bool startAsyncSync(const MarineSettings& cfg);
  bool isSyncRunning() const { return _syncRunning; }

  /**
   * Polls background FreeRTOS worker from main loop.
   * Returns true on the single frame a completed result was swapped in (outOk indicates success).
   */
  bool pollAsyncSync(MarineBundle& outBundle, SyncProgress& outProgress, bool& outOk);

  /** Diagnostic telemetry for Sync & Diagnostics screens */
  uint32_t    lastSuccessMs() const { return _lastSuccessMs; }
  uint32_t    lastAttemptMs() const { return _lastAttemptMs; }
  uint16_t    consecutiveFailures() const { return _consecutiveFailures; }
  uint32_t    syncSuccessCount() const { return _syncSuccessCount; }
  const char* lastError() const { return _lastError; }

  /** Seeds a safe built-in Maharashtra coastal fallback if SD card has no bundle yet. */
  static void loadBuiltInFallback(MarineBundle& outBundle);

private:
  bool               _sdReady            = false;
  volatile bool      _syncRunning        = false;
  volatile bool      _syncResultReady    = false;
  volatile bool      _syncOk             = false;
  uint32_t           _lastSuccessMs      = 0;
  uint32_t           _lastAttemptMs      = 0;
  uint16_t           _consecutiveFailures = 0;
  uint32_t           _syncSuccessCount   = 0;
  char               _lastError[48]      = "NONE";

  SemaphoreHandle_t  _syncMtx            = nullptr;
  TaskHandle_t       _syncTask           = nullptr;
  SyncProgress       _asyncProgress;
  MarineSettings     _asyncCfg;

  MarineBundle*      _stagedBundle       = nullptr;
  RuntimePhase4Cell* _stagedCells        = nullptr;
  uint8_t            _stagedCellCount    = 0;
  RuntimePfzPoint*   _stagedPfz          = nullptr;
  uint8_t            _stagedPfzCount     = 0;

  bool ensureSdMounted();
  bool saveAtomicToSD(const uint8_t* data, size_t len);
  void setProgressSafe(bool active, bool ok, uint8_t pct, const char* stage, const char* detail);
  void emitProgress(const SyncProgressCallback& cb, bool active, bool ok, uint8_t pct, const char* stage, const char* detail);
  bool runSyncPipeline(
      const MarineSettings& cfg,
      MarineBundle& outBundle,
      RuntimePhase4Cell* outCells,
      uint8_t* outCellCount,
      RuntimePfzPoint* outPfz,
      uint8_t* outPfzCount,
      const SyncProgressCallback& cb);

  static void asyncSyncWorker(void* pvArg);
};

#endif
