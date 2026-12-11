#include "../include/torqueshaping.h"
#include <cassert>
#include <cmath>

static bool near(float a, float b) { return std::fabs(a - b) < 0.0001f; }
int main() {
  using namespace TorqueShaping;
  for (int curve = 0; curve <= 100; ++curve) {
    float previous = 0;
    assert(Pedal(0, curve) == 0);
    assert(near(Pedal(100, curve), 100));
    for (int pedal = 0; pedal <= 100; ++pedal) {
      float mapped = Pedal(pedal, curve);
      assert(mapped >= previous - 0.0001f && mapped <= pedal + 0.0001f);
      if (curve == 0) assert(mapped == pedal);
      previous = mapped;
    }
  }
  assert(near(Pedal(10, 100), 1));
  assert(near(Pedal(50, 100), 25));
  assert(near(Pedal(50, 50), 37.5f));

  ZeroCrossing z;
  assert(z.Step(20, 0, 0, 200, 10, 1, false) == 20); // disabled slew
  assert(z.Step(-20, 1, 1, 0, 10, 1, false) == -20); // disabled duration
  z.Reset();
  assert(z.Step(20, 1, 1, 30, 10, 1, false) == 1); // initial take-up
  assert(z.Step(20, 1, 1, 30, 10, 1, false) == 2);
  assert(z.Step(20, 1, 1, 30, 10, 1, false) == 3);
  assert(z.Step(20, 1, 1, 30, 10, 1, false) == 20); // bounded time window
  assert(z.Step(30, 1, 1, 30, 10, 1, false) == 30); // no global slew
  assert(z.Step(-20, 1, 1, 30, 10, 1, false) == -1); // sign reversal
  assert(z.Step(-20, 1, 1, 30, 10, 1, false) == -2);
  assert(near(z.Step(-0.5f, 1, 1, 30, 10, 1, false), -0.5f)); // immediate cut
  assert(z.Step(0, 1, 1, 30, 10, 1, false) == 0);
  assert(z.Step(20, 1, 1, 30, 10, 1, false) == 1); // rearm on zero
  assert(z.Step(20, 1, 1, 30, 10, -1, false) == 1); // direction reset
  assert(z.Step(20, 1, 1, 30, 10, 0, false) == 0);
  assert(z.Step(20, 1, 1, 30, 10, 2, false) == 0); // Park
  assert(z.Step(-20, 1, 1, 30, 10, 1, true) == -1); // brake regen eased
  assert(z.Step(0, 1, 1, 30, 10, 1, true) == 0);
  assert(z.Step(20, 1, 1, 30, 10, 1, false) == 1);
  z.Track(0.25f); // battery/temperature limit reduced actual output
  assert(near(z.Step(20, 1, 1, 30, 10, 1, false), 1.25f));
  z.Reset();
  assert(near(z.Step(20, 1, 1, 15, 10, 1, false), 1));
  assert(near(z.Step(20, 1, 1, 15, 10, 1, false), 1.5f));
  z.Reset();
  assert(near(z.Step(20, 1, 1, 100, 5, 1, false), 0.5f));
  z.Reset();
  assert(near(z.Step(20, 0.3f, 0.1f, 100, 10, 1, false), 0.3f));
  assert(near(z.Step(-20, 0.3f, 0.1f, 100, 10, 1, false), -0.1f));
  assert(near(z.Step(-20, 0.3f, 0.1f, 100, 10, 1, true), -0.2f));
  assert(z.Step(20, 0.3f, 0.1f, 100, 10, 1, true) == 0);
  assert(z.Step(20, 0, 0.1f, 100, 10, 1, false) == 20);
  assert(near(z.Step(-20, 0, 0.1f, 100, 10, 1, false), -0.1f));
  // Alternating torque requests cannot carry old-sign torque across zero.
  z.Reset();
  for (int i = 0; i < 1000; ++i) {
    float target = i % 2 ? 10 : -10;
    float output = z.Step(target, 0.2f, 0.2f, 100, 10, 1, false);
    assert(output * target >= 0 && std::fabs(output) <= 0.2001f);
  }
}
