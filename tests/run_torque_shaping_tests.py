"""Host tests for production throttle code; requires Python 3 and g++ (or CXX)."""
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CXX = os.environ.get("CXX", "g++")


def function(source, signature):
    start = source.index(signature)
    opening = source.index("{", start)
    depth = 1
    end = opening + 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end]


throttle = (ROOT / "src/throttle.cpp").read_text(encoding="utf-8")
utils_source = (ROOT / "src/utils.cpp").read_text(encoding="utf-8")
process = function(utils_source, "float ProcessThrottle(int speed)")
reader = function(utils_source, "float GetUserThrottleCommand()").replace(
    "float GetUserThrottleCommand()", "float GetPhysicalThrottleCommand()")
names = sorted(set(re.findall(r"Param::(\w+)", throttle + process + reader)) -
               {"Get", "GetInt", "GetFloat", "GetBool", "GetAttrib",
                "SetInt", "SetFloat"})
shim = """
#ifndef HOST_UTILS_H
#define HOST_UTILS_H
#include <stdint.h>
#include <cmath>
namespace Param {
enum PARAM_NUM { %s, PARAM_COUNT };
struct Attribute { float max; };
inline float* Values() { static float v[PARAM_COUNT] = {}; return v; }
inline float Get(PARAM_NUM p) { return Values()[p]; }
inline float GetFloat(PARAM_NUM p) { return Get(p); }
inline int GetInt(PARAM_NUM p) { return static_cast<int>(Get(p)); }
inline bool GetBool(PARAM_NUM p) { return Get(p) != 0; }
inline void SetInt(PARAM_NUM p, int v) { Values()[p] = v; }
inline void SetFloat(PARAM_NUM p, float v) { Values()[p] = v; }
inline const Attribute* GetAttrib(PARAM_NUM) {
  static Attribute a = {100}; return &a;
}
}
enum { MOD_OFF, MOD_RUN, ERR_TMPHSMAX, ERR_TMPMMAX, ERR_THROTTLE1,
       ERR_THROTTLE2, ERR_THROTTLE12, ERR_THROTTLE12DIFF, ERR_THROTTLEMODE,
       POTMODE_SINGLECHANNEL, POTMODE_DUALCHANNEL };
namespace AnaIn {
inline int* Values() { static int v[2] = {}; return v; }
struct Input { int index; int Get() { return Values()[index]; } };
extern Input throttle1, throttle2;
}
struct DummyPin { bool Get() { return false; } };
struct DigIo { static DummyPin dummypin; };
struct IOMatrix {
  enum { NOREGEN };
  static DummyPin* GetPinIn(int) { return &DigIo::dummypin; }
};
struct ErrorMessage { static void Post(int) {} };
namespace utils {
inline float changeFloat(float v, float a, float b, float c, float d) {
  return c + (v-a) * (d-c)/(b-a);
}
extern float request;
extern bool usePhysical;
float GetPhysicalThrottleCommand();
inline void PostErrorIfRunning(int) {}
inline float GetUserThrottleCommand() {
  return usePhysical ? GetPhysicalThrottleCommand() : request;
}
}
#endif
""" % ", ".join(names)

integration = r"""
#include "throttle.h"
#include "my_math.h"
#include <cassert>
#include <cmath>
namespace AnaIn { Input throttle1 = {0}, throttle2 = {1}; }
DummyPin DigIo::dummypin;
namespace utils {
float request = 0;
bool usePhysical = false;
READER_FUNCTION
PROCESS_FUNCTION
}
static bool near(float a, float b) { return std::fabs(a-b) < 0.0002f; }
static void setup() {
  utils::usePhysical = false;
  for (int i=0; i<Param::PARAM_COUNT; ++i) Param::Values()[i] = 0;
  Param::SetInt(Param::opmode, MOD_RUN);
  Param::SetInt(Param::dir, 1);
  Param::SetFloat(Param::zcband, 5);
  Param::SetInt(Param::zctransition, 100);
  Param::SetFloat(Param::throtramp, 100);
  Param::SetInt(Param::throtramprpm, 20000);
  Param::SetFloat(Param::tmphsmax, 100);
  Param::SetFloat(Param::tmpmmax, 100);
  Throttle::throtmax = 100;
  Throttle::throtmaxRev = 30;
  Throttle::throtmin = -100;
  Throttle::throtdead = 0;
  Throttle::regenRamp = 100;
  Throttle::speedLimit = 20000;
  Throttle::potmin[0] = 0;
  Throttle::potmax[0] = 1000;
  Throttle::regenendRpm = 100;
  Throttle::regenRpm = 1500;
  Throttle::regenmax = -10;
  Throttle::regenBrake = -10;
  Throttle::ResetTorqueEasing();
}
int main() {
  setup();
  utils::request = 20;
  for (int i=1; i<=10; ++i) assert(near(utils::ProcessThrottle(0), i*0.5f));
  assert(utils::ProcessThrottle(0) == 20); // native ramp outside band
  utils::request = -20;
  assert(utils::ProcessThrottle(0) == 5); // catch band entry
  for (int i=1; i<=20; ++i) assert(near(utils::ProcessThrottle(0), 5-i*0.5f));
  assert(utils::ProcessThrottle(0) == -20);
  // Brake immediately removes drive, then regen uses band easing.
  setup();
  utils::request = 20;
  assert(near(utils::ProcessThrottle(0), 0.5f));
  Param::SetInt(Param::din_brake, 1);
  utils::request = -10;
  assert(near(utils::ProcessThrottle(0), -0.5f));
  assert(near(utils::ProcessThrottle(0), -1));
  // Native ramp can still be slower than easing.
  setup();
  Throttle::regenRamp = 0.1f;
  utils::request = -20;
  assert(near(utils::ProcessThrottle(0), -0.1f));
  // Valid zero releases regen at the existing native rate.
  utils::request = 0;
  assert(near(utils::ProcessThrottle(0), 0));
  // Hard voltage and temperature cuts override the ramp and feed back zero.
  for (int sign=-1; sign<=1; sign+=2) {
    setup();
    utils::request = sign*20;
    assert(near(utils::ProcessThrottle(0), sign*0.5f));
    Param::SetFloat(Param::udcmin, 100);
    Param::SetFloat(Param::udclim, 200);
    Param::SetFloat(Param::udc, sign>0 ? 90 : 210);
    assert(utils::ProcessThrottle(0) == 0);
    Param::SetFloat(Param::udc, 150);
    assert(near(utils::ProcessThrottle(0), sign*0.5f));
    Param::SetFloat(Param::tmpm, 110);
    assert(utils::ProcessThrottle(0) == 0);
  }
  for (int dir=0; dir<=2; dir+=2) {
    setup();
    utils::request = 20;
    utils::ProcessThrottle(0);
    Param::SetInt(Param::dir, dir);
    assert(utils::ProcessThrottle(0) == 0);
    Param::SetInt(Param::dir, 1);
    assert(near(utils::ProcessThrottle(0), 0.5f));
    Param::SetInt(Param::dir, -1);
    assert(near(utils::ProcessThrottle(0), 0.5f));
  }
  Param::SetInt(Param::opmode, MOD_OFF);
  assert(utils::ProcessThrottle(0) == 0);
  setup();
  Param::SetFloat(Param::zcband, 0);
  utils::request = 20;
  assert(utils::ProcessThrottle(0) == 20);
  Param::SetFloat(Param::zcband, 5);
  Param::SetInt(Param::zctransition, 0);
  utils::request = -20;
  assert(utils::ProcessThrottle(0) == -20);
  // Sub-inverter-count increments accumulate in the production float state.
  // IS300H MG2 scales by 35 counts per torque percentage point.
  for (int sign=-1; sign<=1; sign+=2) {
    setup();
    Param::SetFloat(Param::zcband, 0.1f);
    Param::SetInt(Param::zctransition, 1000);
    utils::request = sign*20;
    for (int tick=1; tick<=40; ++tick) {
      const float out = utils::ProcessThrottle(0);
      assert(near(out, sign*tick*0.001f));
      const int raw = static_cast<int>(out*3500/100.0f);
      if (tick<=28) assert(raw == 0);
      if (tick>=29) assert(raw == sign);
    }
  }
  // Drive reductions use an independent down-ramp, with or without easing.
  for (int easing=0; easing<=1; ++easing) {
    setup();
    if (!easing) Param::SetFloat(Param::zcband, 0);
    utils::request = 20;
    for (int i=0; i<12; ++i) utils::ProcessThrottle(0);
    Param::SetFloat(Param::throtrampdown, 2);
    utils::request = -10;
    assert(near(utils::ProcessThrottle(0), 18));
    assert(near(utils::ProcessThrottle(0), 16));
    assert(near(utils::ProcessThrottle(30000), 14)); // no high-rpm bypass
    utils::request = 13;
    assert(near(utils::ProcessThrottle(0), 13)); // small reduction, no overshoot
    utils::request = 0;
    float previous = 13;
    for (int i=0; i<40; ++i) {
      const float out = utils::ProcessThrottle(0);
      assert(out >= 0 && out <= previous && previous-out <= 2.0002f);
      previous = out;
    }
    assert(previous == 0);
    utils::request = 20;
    for (int i=0; i<12; ++i) utils::ProcessThrottle(0);
    utils::request = -10;
    for (int i=0; i<60; ++i) utils::ProcessThrottle(0);
    assert(near(utils::ProcessThrottle(0), -10));
  }
  // Brake, hard cuts and operating state override drive down-ramping.
  setup();
  Param::SetFloat(Param::zcband, 0);
  Param::SetFloat(Param::throtrampdown, 0.01f);
  utils::request = 20;
  assert(utils::ProcessThrottle(0) == 20);
  Param::SetInt(Param::din_brake, 1);
  utils::request = -10;
  assert(utils::ProcessThrottle(0) == -10);
  for (int cut=0; cut<4; ++cut) {
    setup();
    Param::SetFloat(Param::zcband, 0);
    Param::SetFloat(Param::throtrampdown, 2);
    utils::request = 20;
    assert(utils::ProcessThrottle(0) == 20);
    if (cut==0) {
      Param::SetFloat(Param::udcmin, 100);
      Param::SetFloat(Param::udc, 90);
    } else if (cut==1) Param::SetFloat(Param::tmpm, 110);
    else if (cut==2) Param::SetInt(Param::dir, 0);
    else Param::SetInt(Param::opmode, MOD_OFF);
    utils::request = 0;
    assert(utils::ProcessThrottle(0) == 0);
  }
  // A valid physical pedal at its minimum is lift-off, not a fault reset.
  setup();
  Param::SetFloat(Param::zcband, 0);
  Param::SetFloat(Param::throtrampdown, 2);
  utils::request = 20;
  assert(utils::ProcessThrottle(0) == 20);
  Throttle::potmin[0] = 1000;
  Throttle::potmax[0] = 3000;
  Throttle::regenmax = 0;
  AnaIn::Values()[0] = 1000;
  Param::SetInt(Param::potmode, POTMODE_SINGLECHANNEL);
  utils::usePhysical = true;
  assert(near(utils::ProcessThrottle(0), 18));
  // Actual pedal fault returns clear a previously positive drive request.
  for (int mode=0; mode<3; ++mode) {
    setup();
    Param::SetFloat(Param::zcband, 0);
    Param::SetFloat(Param::throtrampdown, 0.01f);
    utils::request = 20;
    assert(utils::ProcessThrottle(0) == 20);
    Throttle::potmin[0] = Throttle::potmin[1] = 1000;
    Throttle::potmax[0] = Throttle::potmax[1] = 3000;
    AnaIn::Values()[0] = AnaIn::Values()[1] = 0;
    Param::SetInt(Param::potmode, mode==0 ? POTMODE_SINGLECHANNEL :
                  mode==1 ? POTMODE_DUALCHANNEL : 99);
    utils::usePhysical = true;
    assert(utils::ProcessThrottle(0) == 0);
    assert(utils::ProcessThrottle(0) == 0);
  }
  // Actual CalcThrottle: curve affects both maps, leaves endpoints/brake.
  setup();
  Param::SetInt(Param::speed, 2000);
  Throttle::regenmax = 0;
  for (int n=0; n<60; ++n) Throttle::CalcThrottle(500, 0, false);
  assert(near(Throttle::CalcThrottle(500, 0, false), 50));
  Param::SetFloat(Param::pedalcurve, 100);
  assert(near(Throttle::CalcThrottle(500, 0, false), 25));
  Param::SetInt(Param::dir, -1);
  assert(near(Throttle::CalcThrottle(500, 0, false), 7.5f));
  Param::SetInt(Param::dir, 1);
  Param::SetInt(Param::spdoffset, 1);
  Param::SetFloat(Param::creeptorque, 6);
  Param::SetInt(Param::creepzerorpm, 300);
  Param::SetInt(Param::speed, 0);
  assert(near(Throttle::CalcThrottle(500, 0, false), 29.5f));
  assert(Throttle::CalcThrottle(500, 0, true) == 0);
  Param::SetInt(Param::speed, 2000);
  assert(Throttle::CalcThrottle(500, 0, true) == -10);
}
""".replace("PROCESS_FUNCTION", process).replace("READER_FUNCTION", reader)

with tempfile.TemporaryDirectory(prefix="zv-torque-tests-") as directory:
    tmp = Path(directory)
    (tmp / "utils.h").write_text(shim, encoding="utf-8")
    (tmp / "my_fp.h").write_text("#include <stdint.h>\n", encoding="utf-8")
    (tmp / "throttle.h").write_text(
        (ROOT / "include/throttle.h").read_text(encoding="utf-8"), encoding="utf-8")
    (tmp / "my_math.h").write_text("""
#include <algorithm>
#include <cmath>
#define MIN(a,b) (std::min<float>((a),(b)))
#define MAX(a,b) (std::max<float>((a),(b)))
#define ABS(a) (std::abs(a))
#define RAMPUP(a,b,c) MIN((a)+(c),(b))
#define RAMPDOWN(a,b,c) MAX((a)-(c),(b))
#define IIRFILTER(a,b,c) ((a)+((b)-(a))/(1 << (c)))
#define IIRFILTERF(a,b,c) IIRFILTER(a,b,c)
""", encoding="utf-8")
    (tmp / "integration.cpp").write_text(integration, encoding="utf-8")
    builds = [
        ("speedoffset", [ROOT / "tests/speedoffset_test.cpp"]),
        ("torqueshaping", [ROOT / "tests/torqueshaping_test.cpp"]),
        ("integration", [ROOT / "src/throttle.cpp", tmp / "integration.cpp"]),
    ]
    for name, sources in builds:
        exe = tmp / (name + (".exe" if os.name == "nt" else ""))
        # Legacy throttle.cpp contains an unrelated unused SpeedFiltered global.
        flags = ["-Wno-error=unused-variable"] if name == "integration" else []
        subprocess.run([CXX, "-std=c++11", "-Wall", "-Wextra", "-Werror",
                        *flags,
                        "-I" + str(tmp), "-I" + str(ROOT / "include"),
                        *map(str, sources), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True)
        print(name + ": passed")
