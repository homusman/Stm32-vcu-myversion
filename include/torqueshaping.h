/*
 * Pedal shaping and bounded zero-crossing torque take-up.
 * SPDX-License-Identifier: GPL-3.0-or-later
 */
#ifndef TORQUESHAPING_H
#define TORQUESHAPING_H

#include <stdint.h>

namespace TorqueShaping {
// 0 = linear, 100 = quadratic. Input/output are pedal percentage, not torque.
inline float Pedal(float percent, float curve) {
  if (!(curve > 0)) return percent; // exact legacy bypass
  if (curve > 100) curve = 100;
  if (percent < 0) percent = 0;
  if (percent > 100) percent = 100;
  const float p = percent * 0.01f;
  return percent * (1.0f - curve * 0.01f * (1.0f - p));
}

class ZeroCrossing {
public:
  ZeroCrossing() : applied(0), remainingMs(0), direction(0) {}
  void Reset() { applied = 0; remainingMs = 0; direction = 0; }
  // Feed back the post-limit request, avoiding hidden state above hard limits.
  void Track(float actual) { applied = actual; }

  // Slew is torque percentage points per 10 ms; dt is explicit for host tests.
  // Only magnitude increases are eased. Reductions and zero requests pass
  // immediately. A sign reversal sheds old torque before building the new sign.
  float Step(float target, float upSlew, float downSlew, uint32_t durationMs,
             uint32_t dtMs, int selectedDirection, bool brake) {
    if (selectedDirection != 1 && selectedDirection != -1) {
      Reset();
      return 0;
    }
    if (direction != selectedDirection) {
      Reset();
      direction = selectedDirection;
    }
    // Brake can never retain positive drive torque; negative brake torque
    // uses the same configurable easing as lift-off regen.
    if (brake && target > 0) target = 0;
    const float slew = target >= 0 ? upSlew : downSlew;
    if (!(slew > 0) || durationMs == 0) {
      remainingMs = 0;
      applied = target;
      return target;
    }
    if (target == 0) {
      applied = 0;
      remainingMs = 0;
      return 0;
    }
    const bool reversal = (target > 0 && applied < 0) ||
                          (target < 0 && applied > 0);
    if (applied == 0 || reversal) {
      applied = 0;
      remainingMs = durationMs;
    }
    if (remainingMs > 0) {
      const uint32_t easedMs = dtMs < remainingMs ? dtMs : remainingMs;
      const float delta = slew * (static_cast<float>(easedMs) / 10.0f);
      if (target > 0 && target > applied + delta)
        applied += delta;
      else if (target < 0 && target < applied - delta)
        applied -= delta;
      else
        applied = target;
      remainingMs -= easedMs;
    } else {
      applied = target;
    }
    return applied;
  }
private:
  float applied;
  uint32_t remainingMs;
  int direction;
};
}
#endif
