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
      if (curve == 0)
        assert(mapped == pedal);
      previous = mapped;
    }
  }
  assert(near(Pedal(10, 100), 1));
  assert(near(Pedal(50, 100), 25));
  assert(near(Pedal(50, 50), 37.5f));

  assert(LimitBand(0, 20, 0, 100, 10) == 20);
  assert(LimitBand(0, -20, 5, 0, 10) == -20);
  assert(near(LimitBand(0, 20, 5, 100, 10), 0.5f));
  assert(near(LimitBand(0, -20, 5, 100, 5), -0.25f));
  assert(LimitBand(20, -20, 5, 100, 10) == 5);
  assert(LimitBand(-20, 20, 5, 100, 10) == -5);
  float output = 5;
  for (int i = 0; i < 20; ++i)
    output = LimitBand(output, -20, 5, 100, 10);
  assert(near(output, -5)); // full crossing is twice the transition time
  assert(LimitBand(output, -20, 5, 100, 10) == -20);
  assert(near(LimitBand(1, 0.1f, 5, 100, 10), 0.5f));
  assert(near(LimitBand(-1, -0.1f, 5, 100, 10), -0.5f));
  assert(near(LimitBand(0, 0.1f, 5, 100, 10), 0.1f));
  assert(LimitBand(0, 20, 5, 1, 10) == 5); // no overshoot
  assert(near(LimitBand(0, 0.05f, 5, 5000, 10), 0.01f));
}
