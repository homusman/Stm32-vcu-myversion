# Unified creep and lift-off regen (experimental)

Experimental Drive-only speed-dependent pedal mapping for ZombieVerter.
This change has host coverage but is not yet validated on the STM32 or vehicle.

## Behaviour

New parameters use previously unused IDs 157–159:

| Parameter | Default | Meaning |
|---|---:|---|
| spdoffset | 0 | Enable the new Drive-only pedal map |
| creeptorque | 0% | Lift-off torque at standstill (0–20%) |
| creepzerorpm | 300 rpm | Lift-off torque crosses zero here |
| regenrpm | existing | Full lift-off regen reached here |
| regenmax | existing | Negative lift-off torque cap |

Require 0 < creepzerorpm < regenrpm. Invalid geometry returns a zero
lift-off endpoint. This still permits normal pedal drive torque.
These are normalized inverter torque percentages, not Nm or pedal percentages.

The endpoint falls linearly from creeptorque at zero rpm to zero at
creepzerorpm, then linearly to regenmax at regenrpm, and stays capped.
Pedal mapping is endpoint + pedal_fraction * (throtmax - endpoint).
This fades the offset as the pedal rises and preserves full-pedal torque.
It is continuous but its slope may change at the crossover.

With spdoffset=0 the original map is retained. Reverse uses its original
map including revRegen. Brake input bypasses creep and retains the original
regenBrake / regenendrpm / regenrpm map. Brake regen replaces rather than adds
to lift-off regen, so changing brake state can change the torque request.
NOREGEN suppresses the new negative endpoint but does not suppress creep or
the existing brake-regen branch.

No idle controller is called in the inspected GetUserThrottleCommand path.
CalcIdleSpeed is an unused proportional helper in this snapshot; it is left
in place for compatibility. The new curve is itself proportional speed
feedback with saturation, not removal of all speed feedback.

## Integration and limits

The map runs inside CalcThrottle, after channel selection, pedal normalization,
deadband and the existing pedal averaging, before ProcessThrottle limits and
ramping. Neutral/Park/invalid direction returns zero from CalcThrottle.
The existing run-mode gating and downstream rolling-direction correction remain.
The existing pedal fault fallback policy is unchanged.

No new rpm filter is introduced. Tune feedback slope from logged results before
adding delay. The existing 50-sample pedal average remains, as does the existing
native regen ramp. Positive drive reductions now use throtrampdown (see
TORQUE_SHAPING.md); setting it to zero restores immediate drive reductions
outside any configured zero-crossing band.

Existing voltage/current/temperature/speed limits remain in the request path.
See TORQUE_SHAPING.md for optional zero-crossing easing and pedal shaping.
With easing enabled, hard limits run after the band-limited native ramp and
feed its state back to the final output; the following limits-before-ramp caveat applies
when easing is disabled.
This patch does not add BMS charge-limit integration or validate that existing
limits meet the battery requirements. In particular, existing ramp state can
delay a reduction in negative torque because limiting happens before ramping.
That pre-existing behaviour needs separate review before vehicle testing.

Positive creep starts whenever Drive is enabled and the brake is released,
including on a hill. It has no hill hold, timeout, handbrake inhibit or speed
sensor freshness check. Absolute rpm is used, consistent with the existing
map: it is not a signed rollback controller. Verify signed speed and
reversemotor configuration with the existing downstream direction correction.

## Verification

Host test: g++ -std=c++11 -Wall -Wextra -Werror tests/speedoffset_test.cpp
-o speedoffset_test.exe, then run the executable.
Tests cover curve endpoints, continuity-adjacent monotonic sweeps, bounds,
pedal blending, drive derating, no-regen and invalid geometry.

A full STM32 build and hardware tests are still required; host tests do not
exercise the embedded dependencies, communications or target toolchain.
Start with creep disabled (default), then verify brake cancellation, Drive /
Neutral / Park / Reverse, no-regen, low drive limits, parameter errors, battery
charge limits and rollback behaviour on a controlled test setup.
Log raw pedal, mapped request, final request, signed rpm, brake, direction,
DC current/voltage and both motor torque commands. The numerical examples in
the host test are test vectors, not recommended vehicle settings.
