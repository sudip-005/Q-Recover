#include <Adafruit_NeoPixel.h>
#include "Panel.h"

// Classic ESP32 DevKit, USB UART and a 5 V GRB serpentine matrix.
constexpr uint8_t DATA_PIN = 18;
Adafruit_NeoPixel matrix(256, DATA_PIN, NEO_GRB + NEO_KHZ800);
Panel panel;
const uint32_t palette[] = {0x000000, 0x3c78ca, 0x18aeaf, 0x699dfc, 0xaf84fa,
                            0xff695f, 0x4bf3c3, 0x89d7ff, 0xffcf84};
uint32_t lastFrame = 0;
bool active = false;

void setup() {
  Serial.begin(115200);
  matrix.begin();
  matrix.setBrightness(12);
  matrix.clear();
  matrix.show();
}

void loop() {
  while (Serial.available() > 0) {
    if (!panel.feed(Serial.read())) continue;
    for (unsigned i = 0; i < 256; ++i)
      matrix.setPixelColor(Panel::position(i), palette[panel.pixels[i]]);
    matrix.show();
    lastFrame = millis();
    active = true;
  }
  if (active && uint32_t(millis() - lastFrame) > 2000) {
    matrix.clear();
    matrix.show();
    active = false;
  }
  delay(1);
}
