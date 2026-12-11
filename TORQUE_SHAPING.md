# Experimental torque-band easing and pedal shaping

Defaults preserve existing behavior. Easing uses the existing throttleRamped
float state in RampThrottle; there is no separate timer or integrator.

| Parameter | Range | Default | Effect |
|---|---|---|---|
| zcband | 0-10 torque % | 0 | Symmetric band half-width around zero; 0 disables |
| zctransition | 0-5000 ms | 0 | Zero-to-band-edge time at the easing rate; 0 disables |
| pedalcurve | 0-100 % | 0 | Linear-to-quadratic pedal blend |

rate [%/ms] = zcband / zctransition

Each 10 ms tick allows zcband * 10 / zctransition percentage points. Example:
2% and 100 ms gives 0.2 percentage points per tick. Full -band to +band takes
2 * zctransition. A slower native ramp increases the actual transition time.
Torque % means normalized torque, not pedal travel or Nm. Configure the band
using actual drivetrain torque scaling; a low percentage alone does not
establish safety.

The limit applies to both torque signs and both directions of change,
including brake regen. Small previous-sign torque can remain during a
crossing. Native candidates entering from outside stop at the near band edge;
eased steps stop at the far edge before native ramping resumes next tick.
This prevents large requests skipping the band. Outside, native ramping applies.
Explicit upstream zero/fault requests, Neutral/Park/Off, invalid direction,
direction changes and hard limits override easing and clear/track ramp state.

Enabled pipeline: pedal averaging -> pedalcurve -> torque mapping -> native
ramp with band limit -> voltage/current/speed/temperature and absolute limits
-> direction mapping -> inverter. Final limited float output feeds back into
the ramp. Either parameter zero preserves the original limits-before-ramp path.
The existing pedal limp policy and BMS integration are unchanged.

IDs 164/165 are new. Experimental zcup/zcdown/zctime IDs 160/163/161 are retired,
so old saved settings cannot silently become band/time. Pedalcurve keeps 162.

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

Run python tests/run_torque_shaping_tests.py (Python 3 and g++, or CXX).
Tests cover pedal shaping, band entry/exit, both crossings, symmetric changes,
small requests, tick scaling, short/long times, native slower ramps, brake regen,
disabled settings, direction/reset behavior, and hard voltage/temperature cuts.
The harness compiles actual throttle source and extracts ProcessThrottle with
host hardware stubs. Full STM32 build and hardware validation remain required.
Log target, final potnom, speed, brake, direction and motor commands.

## Resolution

Easing, ramp feedback, ProcessThrottle return and SetTorque input use float;
telemetry potnom is not read back into this torque path. The IS300H driver
scales MG2 by 3500/100, truncates to integer, then packs signed 16-bit torque
into two bytes. One raw count is 100/3500 = 0.028571 torque percentage points.
Fractional-count easing increments remain in float state and accumulate across
ticks. The integration regression checks 0.001 percentage-point increments:
raw output remains zero through tick 28, then becomes +/-1 at tick 29.
Driver scaling/packing was checked against the repository's GS450H.cpp/.h;
that driver is absent from this partial local checkout and is not host-built.
