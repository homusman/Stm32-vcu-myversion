"""Compile actual DigIo and extracted production shifter functions with GPIO stubs."""
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def function(source, signature):
    start = source.index(signature)
    end = source.index("{", start) + 1
    depth = 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end]


utils = (ROOT / "src/utils.cpp").read_text(encoding="utf-8")
main = (ROOT / "src/stm32_vcu.cpp").read_text(encoding="utf-8")
update = function(main, "static void UpdateDirPins()")
inputs = function(utils, "void GetDigInputs(CanHardware *can)")
select = function(utils, "void SelectDirection(Vehicle *vehicle, Shifter *shifter)")
names = sorted(set(re.findall(r"Param::(\w+)", update + inputs + select)) -
               {"GetInt", "GetBool", "SetInt"})
shim = r'''
#include <cassert>
#include <cstdlib>
#include "param_prj.h"
#include "digio.h"
#define ABS(x) std::abs(x)
namespace Param {
enum PARAM_NUM { NAMES, PARAM_COUNT };
static int values[PARAM_COUNT];
int GetInt(PARAM_NUM p) { return values[p]; }
bool GetBool(PARAM_NUM p) { return GetInt(p) != 0; }
void SetInt(PARAM_NUM p, int v) { values[p] = v; }
}
enum { ERR_CANTIMEOUT };
struct ErrorMessage { static void Post(int) {} };
struct CanHardware { int GetLastRxTimestamp() { return 0; } };
int rtc_get_counter_val() { return 0; }
struct Vehicle {
  enum gear { PARK, REVERSE, NEUTRAL, DRIVE };
  bool active = false;
  gear selected = NEUTRAL;
  bool GetGear(gear& g) { g = selected; return active; }
};
struct Shifter {
  enum Sgear { PARK, REVERSE, NEUTRAL, DRIVE };
  bool active = false;
  Sgear selected = NEUTRAL;
  bool GetGear(Sgear& g) { g = selected; return active; }
};
'''.replace("NAMES", ", ".join(names))

test = r'''
Vehicle vehicle;
Shifter shifter;
CanHardware can;
void setup(int mode = DIR_BUTTONINVERTED) {
  for (int& value : Param::values) value = 0;
  for (uint16_t& value : raw) value = 0;
  vehicle.active = shifter.active = false;
  Param::SetInt(Param::dirmode, mode);
  Param::SetInt(Param::opmode, MOD_RUN);
  DIG_IO_CONFIGURE(DIG_IO_LIST);
  UpdateDirPins();
}
int step(bool forwardHigh, bool reverseHigh, int canio = 0) {
  raw[GPIOB] = (forwardHigh ? GPIO4 : 0) | (reverseHigh ? GPIO3 : 0);
  Param::SetInt(Param::canio, canio);
  utils::GetDigInputs(&can);
  utils::SelectDirection(&vehicle, &shifter);
  return Param::GetInt(Param::dir);
}
int main() {
  setup();
  assert(configured[GPIOB][4] == GPIO_CNF_INPUT_FLOAT);
  assert(configured[GPIOB][3] == GPIO_CNF_INPUT_FLOAT);
  assert(step(true, true) == 0);
  assert(step(false, true) == 1);
  assert(step(true, true) == 1);
  assert(step(true, false) == -1);
  assert(step(true, true) == -1);
  assert(step(false, false) == 0);
  assert(step(true, true, CAN_IO_FWD) == 1);
  assert(step(true, true, CAN_IO_REV) == -1);
  assert(step(true, true, CAN_IO_FWD | CAN_IO_REV) == 0);
  assert(step(false, true, CAN_IO_REV) == 0);
  for (int mode=0; mode<=4; ++mode) {
    setup(mode);
    assert(step(false, false) == (mode == DIR_DEFAULTFORWARD ? 1 : 0));
    assert(!Param::GetBool(Param::din_forward));
    assert(!Param::GetBool(Param::din_reverse));
    assert(step(true, false) == ((mode & DIR_REVERSED) ? -1 : 1));
    assert(step(false, true) == ((mode & DIR_REVERSED) ? 1 : -1));
    Param::SetInt(Param::dirmode, DIR_BUTTONINVERTED);
    UpdateDirPins();
    assert(step(true, false) == -1);
    Param::SetInt(Param::dirmode, mode);
    UpdateDirPins();
    assert(step(false, true) == ((mode & DIR_REVERSED) ? 1 : -1));
  }
  setup();
  vehicle.active = true;
  vehicle.selected = Vehicle::PARK;
  assert(step(false, true) == 2);
  vehicle.active = false;
  shifter.active = true;
  shifter.selected = Shifter::REVERSE;
  assert(step(false, true) == -1);
  setup();
  Param::SetInt(Param::DirChange, 2);
  Param::SetInt(Param::DirChangeRpm, 500);
  assert(step(false, true) == 0);
  raw[GPIOA] = GPIO15;
  assert(step(false, true) == 1);
  Param::SetInt(Param::speed, 600);
  assert(step(true, false) == 1);
  Param::SetInt(Param::speed, 0);
  assert(step(true, false) == -1);
  Param::SetInt(Param::DriveInhibit, 1);
  Param::SetInt(Param::PlugDet, 1);
  assert(step(false, true) == 0);
}
'''

with tempfile.TemporaryDirectory(prefix="zv-shift-tests-") as directory:
    tmp = Path(directory)
    gpio = tmp / "libopencm3/stm32/gpio.h"
    gpio.parent.mkdir(parents=True)
    defines = "\n".join("#define GPIO" + port + " " + str(i)
                        for i, port in enumerate("ABCDEFG"))
    defines += "\n" + "\n".join("#define GPIO" + str(i) + " " + str(1 << i)
                                for i in range(16))
    gpio.write_text(r'''
#pragma once
#include <stdint.h>
DEFINES
enum { GPIO_MODE_INPUT, GPIO_MODE_OUTPUT_50_MHZ };
enum { GPIO_CNF_INPUT_PULL_UPDOWN, GPIO_CNF_INPUT_FLOAT, GPIO_CNF_INPUT_ANALOG,
       GPIO_CNF_OUTPUT_PUSHPULL, GPIO_CNF_OUTPUT_OPENDRAIN, GPIO_CNF_OUTPUT_ALTFN_PUSHPULL };
extern uint16_t raw[7];
extern int configured[7][16];
inline uint16_t gpio_get(uint32_t port, uint16_t pin) { return raw[port] & pin; }
inline void gpio_set(uint32_t port, uint16_t pin) { raw[port] |= pin; }
inline void gpio_clear(uint32_t port, uint16_t pin) { raw[port] &= ~pin; }
inline void gpio_toggle(uint32_t port, uint16_t pin) { raw[port] ^= pin; }
inline void gpio_set_mode(uint32_t port, uint8_t, uint8_t cnf, uint16_t pin) {
  for (int bit=0; bit<16; ++bit) if (pin & (1 << bit)) configured[port][bit] = cnf;
}
'''.replace("DEFINES", defines), encoding="utf-8")
    # Compile the pinned dependency rather than a reimplementation of DigIo.
    # Copying these two files excludes unrelated optional busio headers.
    for path in ("include/digio.h", "src/digio.cpp"):
        (tmp / Path(path).name).write_text(
            (ROOT / "libopeninv" / path).read_text(encoding="utf-8"), encoding="utf-8")
    source = tmp / "shift.cpp"
    source.write_text(shim + "\nuint16_t raw[7] = {};\nint configured[7][16] = {};\n" +
                      update + "\nnamespace utils {\n#define CAN_TIMEOUT 1\n" +
                      inputs + "\n" + select + "\n}\n" + test, encoding="utf-8")
    exe = tmp / ("shift.exe" if os.name == "nt" else "shift")
    subprocess.run([os.environ.get("CXX", "g++"), "-std=c++17", "-Wall", "-Wextra",
                    "-Werror", "-I" + str(tmp), "-I" + str(ROOT / "include"),
                    str(tmp / "digio.cpp"), str(source), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
    print("shift input path: passed")
