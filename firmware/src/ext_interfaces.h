#pragma once

#include <stdint.h>
#include <stddef.h>

/**
 * Architecture-ready external marine bus descriptors.
 * All external hardware interfaces not physically wired to the DOIT ESP32
 * DEVKIT V1 breadboard MUST report connected = false / "NOT CONNECTED".
 * Never fabricate synthetic readings when hardware is absent.
 */

enum ExtBusId : uint8_t {
  EXT_SOUNDER_NMEA0183 = 0,
  EXT_AIS_NMEA0183     = 1,
  EXT_BARO_I2C_BMP280  = 2,
  EXT_BUZZER_ALARM_IO  = 3,
  EXT_INTERFACE_COUNT  = 4
};

struct ExtHardwareDescriptor {
  const char* name;
  const char* protocol;
  const char* pinHint;
  bool        connected;
  const char* statusText;
};

inline const ExtHardwareDescriptor* getExtHardwareDescriptors(size_t& outCount) {
  static const ExtHardwareDescriptor kExtInterfaces[EXT_INTERFACE_COUNT] = {
    {"Depth Sounder",  "NMEA0183 DBT/DPT", "UART1 Unassigned", false, "NOT CONNECTED"},
    {"AIS Receiver",   "NMEA0183 VDM/VDO", "UART1 Unassigned", false, "NOT CONNECTED"},
    {"Barometer",      "I2C 0x76/0x77",    "SDA21/SCL22 Idle", false, "NOT CONNECTED"},
    {"Alarm Buzzer",   "GPIO PWM / Tone",  "GPIO Unassigned",  false, "NOT CONNECTED"}
  };
  outCount = EXT_INTERFACE_COUNT;
  return kExtInterfaces;
}
