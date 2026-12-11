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
  if (!(curve > 0))
    return percent; // exact legacy bypass
  if (curve > 100)
    curve = 100;
  if (percent < 0)
    percent = 0;
  if (percent > 100)
    percent = 100;
  const float p = percent * 0.01f;
  return percent * (1.0f - curve * 0.01f * (1.0f - p));
}

// Constrain the native ramp candidate using its existing output state.
// Time is zero-to-band-edge; a complete polarity crossing takes 2*time.
inline float LimitBand(float previous, float candidate, float band,
                       float timeMs, float dtMs) {
  if (!(band > 0) || !(timeMs > 0))
    return candidate;
  if (previous > band)
    return candidate < band ? band : candidate;
  if (previous < -band)
    return candidate > -band ? -band : candidate;
  if (previous == band && candidate >= previous)
    return candidate;
  if (previous == -band && candidate <= previous)
    return candidate;
  const float delta = band * dtMs / timeMs;
  if (candidate > previous) {
    // Stop at the edge before returning to the native rate next tick.
    const float ceiling = previous + delta < band ? previous + delta : band;
    return candidate < ceiling ? candidate : ceiling;
  }
  if (candidate < previous) {
    const float floor = previous - delta > -band ? previous - delta : -band;
    return candidate > floor ? candidate : floor;
  }
  return candidate;
}
} // namespace TorqueShaping
#endif
