#pragma once
#include <stdint.h>

// A frame is applied atomically only after the prefix, length and checksum match.
struct Panel {
  uint8_t pixels[256] = {};
  char line[263];
  unsigned count = 0;

  static int hexDigit(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    return -1;
  }
  static unsigned position(unsigned i) {
    return (i / 16) % 2 ? 16 * (i / 16) + 15 - i % 16 : i;
  }
  bool feed(char c) {
    if (c != '\n') {
      if (count < sizeof line) line[count++] = c;
      else count = sizeof line + 1;
      return false;
    }
    unsigned n = count;
    count = 0;
    if (n != sizeof line || line[0] != 'Q' || line[1] != 'R' ||
        line[2] != '1' || line[3] != ':' || line[260] != ':') return false;
    int hi = hexDigit(line[261]), lo = hexDigit(line[262]);
    if (hi < 0 || lo < 0) return false;
    uint8_t sum = 0;
    for (unsigned i = 0; i < 256; ++i) {
      char v = line[4 + i];
      if (v < '0' || v > '8') return false;
      sum += v - '0';
    }
    if (sum != 16 * hi + lo) return false;
    for (unsigned i = 0; i < 256; ++i) pixels[i] = line[4 + i] - '0';
    return true;
  }
};
