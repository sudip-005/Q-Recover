# Optional LED wall

Select LED wall and run a recovery to use the on-screen display. It works offline. The ESP32 mirrors 256 palette values and receives no JPEG data. Only connect your own programmed board.

## Parts and wiring

This example targets a classic ESP32 DevKit with GPIO18 available, USB data cable, 16 × 16 serpentine 5 V WS2812B / NeoPixel-compatible RGB matrix, 74AHCT125 level shifter and a separate regulated supply rated for your panel. Confirm voltage, pixel order and current requirements against the exact panel datasheet. Some panels require power injection at multiple points. Use appropriately rated wiring, connectors and overcurrent protection.

With power disconnected, make the following connections.

| From | To |
|---|---|
| Panel power supply 5 V and ground | Matrix power terminals with the correct polarity |
| ESP32 ground | Common ground with panel, shifter and panel supply |
| ESP32 GPIO18 | 74AHCT125 channel input |
| Shifter VCC and GND | 5 V and common ground. Ground the active-low enable for that channel |
| Shifter output | First pixel DIN through a 330 Ω resistor near DIN |
| 1,000 µF electrolytic capacitor rated at least 6.3 V | Across the panel supply input with correct polarity |

Power the ESP32 through USB. Keep panel power off the ESP32 pins and USB rail. Power the panel before the controller. Shut the controller down first. Brightness is intentionally low in firmware and does not replace a suitably sized supply. Follow [Adafruit’s NeoPixel electrical guidance](https://learn.adafruit.com/adafruit-neopixel-uberguide/best-practices).

## Connect

1. In Arduino IDE, install Espressif’s ESP32 board support and the Adafruit NeoPixel library. Open [StudioMatrix.ino](StudioMatrix/StudioMatrix.ino) with [Panel.h](StudioMatrix/Panel.h) in the same directory. Select the matching board and port, upload, then close Serial Monitor.
2. Open Studio over HTTPS or [localhost](http://127.0.0.1:8090/) with a desktop browser that supports [Web Serial](https://developer.mozilla.org/en-US/docs/Web/API/Web_Serial_API). Use local mode if your browser blocks serial access on the hosted page.
3. Choose **LED wall**, **Connect ESP32**, then select only the port for this board. **USB open** confirms a writable port. The one-way protocol cannot confirm that the physical pixels are lit.
4. Select **Run recovery** or start the **Demo tour**. Press **Disconnect** when done. The sketch clears the LEDs after two seconds without a valid frame.

## Mapping and test

Each LED represents 16 adjacent 4 KiB clusters. The first row starts at cluster zero. Odd physical rows are reversed for serpentine wiring. Adapt `Panel::position` for other panel layouts. Red damage takes priority over mint read-back and purple released clusters. Gold marks scan progress and the background is dim.

At 115200 baud, one ASCII frame contains `QR1:`, 256 palette digits from 0 through 8 in row-major order, a colon, the low byte of the sum of numeric indices as two lowercase hexadecimal digits, and a newline. The receiver drops malformed frames and preserves the last valid display until timeout. This checksum only detects transport errors.

From the phase9 directory, run `bash run.sh --test -k serial_protocol` with Node.js and g++ to exercise the actual encoder and firmware parser. This test does not establish electrical operation.
