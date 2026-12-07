// MatsyaAI — TFT_eSPI User_Setup.h for Arduino IDE 2 Compatibility
// Matches platformio.ini VSPI pinout for 2.8" ST7789 240x320 (Non-Touch)
// Copy this file into libraries/TFT_eSPI/User_Setup.h when compiling in Arduino IDE 2.

#ifndef USER_SETUP_LOADED
#define USER_SETUP_LOADED
#endif

#define ST7789_DRIVER
#define TFT_WIDTH  240
#define TFT_HEIGHT 320

// Hardware VSPI shared cleanly with SD Card (SD_CS = GPIO 5 via SpiBusGuard)
#define TFT_MISO 19
#define TFT_MOSI 23
#define TFT_SCLK 18
#define TFT_CS   15
#define TFT_DC    2
#define TFT_RST   4

// Non-touch display
#define TOUCH_CS -1

// Enable SPI bus transactions so TFT_eSPI safely shares VSPI with SD card
#define SUPPORT_TRANSACTIONS

#define LOAD_GLCD
#define LOAD_FONT2
#define LOAD_FONT4
#define LOAD_GFXFF
#define SMOOTH_FONT

#define SPI_FREQUENCY      27000000
#define SPI_READ_FREQUENCY 16000000
