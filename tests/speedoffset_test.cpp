#include "../include/speedoffset.h"
#include <cassert>
#include <cmath>

static bool near(float a, float b) { return std::fabs(a - b) < 0.0001f; }
int main() {
  using namespace SpeedOffset;
  assert(near(Endpoint(0, 6, 300, 1500, -12), 6));
  assert(near(Endpoint(150, 6, 300, 1500, -12), 3));
  assert(near(Endpoint(300, 6, 300, 1500, -12), 0));
  assert(near(Endpoint(900, 6, 300, 1500, -12), -6));
  assert(near(Endpoint(1500, 6, 300, 1500, -12), -12));
  assert(near(Endpoint(20000, 6, 300, 1500, -12), -12));
  assert(Endpoint(0, 6, 0, 1500, -12) == 0);
  assert(Endpoint(0, 6, 1500, 1500, -12) == 0);
  assert(Endpoint(0, 6, 1600, 1500, -12) == 0);
  assert(Endpoint(-1, 6, 300, 1500, -12) == 0);
  assert(Endpoint(0, -1, 300, 1500, -12) == 0);
  assert(Endpoint(0, 6, 300, 1500, 12) == 0);
  assert(Endpoint(900, 6, 300, 1500, 0) == 0); // no-regen switch
  assert(near(Blend(0, 6, 100), 6));
  assert(near(Blend(50, 6, 100), 53));
  assert(near(Blend(100, -12, 100), 100));
  assert(near(Blend(0, 6, 2), 2)); // reduced drive limit
  assert(near(Blend(0, 6, 0), 0));
  assert(near(Blend(-1, 6, 100), 6));
  assert(near(Blend(101, 6, 100), 100));
  float previous = 6;
  for (int rpm = 0; rpm <= 20000; ++rpm) {
    float offset = Endpoint(rpm, 6, 300, 1500, -12);
    assert(offset <= previous + 0.0001f && offset >= -12);
    previous = offset;
    for (int pedal = 0; pedal <= 100; ++pedal) {
      float torque = Blend(pedal, offset, 100);
      assert(torque >= offset - 0.0001f && torque <= 100.0001f);
      if (pedal < 100)
        assert(Blend(pedal + 1, offset, 100) >= torque);
    }
  }
}
