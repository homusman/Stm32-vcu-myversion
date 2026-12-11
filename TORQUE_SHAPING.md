# Experimental zero-crossing take-up and pedal shaping

These controls are independent of spdoffset. All new defaults preserve the
existing pedal mapping and torque pipeline. This is torque request shaping,
not measured active damping or a confirmed cure for the EV86 oscillation.

| Parameter | Range | Default | Effect |
|---|---|---|---|
| zcup | 0–100 %/10ms | 0 | Maximum build-up of positive drive torque during take-up; 0 bypasses this side |
| zcdown | 0–100 %/10ms | 0 | Maximum build-up of negative regen torque during take-up; 0 bypasses this side |
| zctime | 0–5000 ms | 0 | Duration of each take-up window; 0 disables |
| pedalcurve | 0–100 % | 0 | Blend from linear (0) to quadratic (100) pedal travel |

Slew units are normalized torque percentage points per 10 ms, not percent of
the current torque. For example, 0.2 means 20 percentage points per second.
This is a unit illustration, not a hardware-specific tuning recommendation.
Parameter IDs 160–163 are new; no existing saved parameter ID is repurposed.

## Torque take-up

Starting from zero, or reversing requested torque polarity, starts a zctime
window. Torque of the previous sign is removed immediately; magnitude of
the new sign builds no faster than zcup (positive) or zcdown (negative).
These signs are relative to selected travel direction, not rotor direction.
This applies to either torque sign
and Drive/Reverse, upstream of the existing rolling-direction correction.
Same-sign reductions and explicit zero requests pass immediately through this
stage. Reaching the requested torque early does not restart the timer.
Returning to zero or reversing sign rearms it; there is no zero deadband.

When the window expires, the extra slew limit ends and the native ramp resumes
authority. If the request is still far from the output, this can produce a
steeper rise (especially since native negative torque ramping may differ).
Choose duration and slew together; duration is not a guarantee of smooth
settling for arbitrarily large requests. This is not a global torque slew cap.

Brake-requested regen is eased with zcdown too. Positive torque is removed
immediately on braking, then negative torque builds from zero. The native
brake-regen engagement ramp also applies, so whichever is slower wins.
No extra delay is added to releasing drive torque or reducing regen.
Easing brake regen delays its contribution to deceleration; the service brake
must provide the required braking independently.
Neutral, Park, invalid direction, leaving Run and direction changes reset state.
Upstream zero returns, including pedal fault returns, clear retained torque.
The existing one-valid-pedal/dual-channel limp policy is unchanged.

With easing enabled the pipeline is:

pedal/deadband -> existing pedal averaging -> pedalcurve -> creep/regen map
-> zero-crossing easing -> native ramp -> voltage/current/speed/temperature
limits -> absolute torque bounds -> motor direction and motor-specific mapping.

Post-limit output is fed back to both slew states, so they do not accumulate
hidden torque above a hard limit. Hard limits can cut torque immediately.
With both zcup=0 and zcdown=0, or with zctime=0, the original limits-before-native-ramp ordering
is retained, including its existing limitations. This intentional difference
is necessary to prevent the new stateful feature overriding a hard limit.

## Pedal curve

For normalized pedal p in [0,1] and a=pedalcurve/100:

mapped_p = (1-a)*p + a*p*p

At pedalcurve=100, 10/25/50/75/100% pedal becomes 1/6.25/25/56.25/100%.
It runs after the existing averaging, so the averaging thresholds are unchanged,
and before either legacy or speed-offset mapping. It therefore changes the
pedal position at which regen transitions into drive. Lift-off torque and
full-pedal torque stay unchanged. Brake-pedal regen bypasses the pedal curve.
Forward and Reverse both use the same curve.

## Validation and testing

Host tests cover pedal bounds/endpoints/monotonicity, disabled behaviour,
launch, both crossing directions, zero rearming, time expiry, reductions,
brake regen easing, independent rates, direction changes, Park/Neutral, and tracking hard-limit cuts.
The integration test harness compiles the actual throttle source and extracts
the actual ProcessThrottle function with minimal host hardware stubs; it is
not a full embedded build or substitute for inverter/hardware validation.

Keep spdoffset off initially to isolate these controls. First compare pedalcurve
alone, then configure zcup, zcdown and zctime. Log pedal, request, final potnom,
signed rpm, brake, direction and motor torque commands. A zero-crossing slew
limit reduces excitation; sustained 2 Hz resonance may still need a separate
diagnosis. Existing pedal averaging, BMS-limit integration and speed freshness
remain separate concerns.

Run all host tests with: python tests/run_torque_shaping_tests.py
Requires Python 3 and g++ (or set CXX to the compiler executable).
