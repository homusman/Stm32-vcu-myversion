/*
 * Speed-dependent lift-off torque endpoint.
 * SPDX-License-Identifier: GPL-3.0-or-later
 */
#ifndef SPEEDOFFSET_H
#define SPEEDOFFSET_H

namespace SpeedOffset {
// All torque values are percentage points, not Nm. Speed is an rpm magnitude.
// Invalid geometry fails to zero; no state, integral action or filtering.
inline float Endpoint(float rpm, float creep, float zeroRpm, float fullRegenRpm,
                      float regen) {
  if (!(zeroRpm > 0) || !(fullRegenRpm > zeroRpm) || !(creep >= 0) ||
      !(regen <= 0) || !(rpm >= 0))
    return 0;
  if (rpm < zeroRpm)
    return creep * (1.0f - rpm / zeroRpm);
  if (rpm < fullRegenRpm)
    return regen * ((rpm - zeroRpm) / (fullRegenRpm - zeroRpm));
  return regen;
}

inline float Blend(float pedalPercent, float endpoint, float driveLimit) {
  if (driveLimit < 0)
    driveLimit = 0;
  if (endpoint > driveLimit)
    endpoint = driveLimit;
  if (pedalPercent < 0)
    pedalPercent = 0;
  if (pedalPercent > 100)
    pedalPercent = 100;
  return endpoint + (driveLimit - endpoint) * (pedalPercent * 0.01f);
}
} // namespace SpeedOffset
#endif
