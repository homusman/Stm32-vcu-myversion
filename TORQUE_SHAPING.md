# Experimental torque-band easing and pedal shaping

Band easing and pedal shaping are opt-in. Drive down-ramping defaults to 10
percentage points per 10 ms. Easing uses the existing throttleRamped
float state in RampThrottle; there is no separate timer or integrator.

| Parameter | Range | Default | Effect |
|---|---|---|---|
| throtrampdown | 0-100 %/10ms | 10 | Maximum drive-torque reduction per tick; 0 disables |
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
Pedal fault returns, Neutral/Park/Off, invalid direction,
direction changes and hard limits override easing and clear/track ramp state.

Enabled pipeline: pedal averaging -> pedalcurve -> torque mapping -> native
ramp with band limit -> voltage/current/speed/temperature and absolute limits
-> direction mapping -> inverter. Final limited float output feeds back into
the ramp. The original limits-before-ramp path applies only when both down-ramping and
band easing are disabled.
Valid zero torque is normal lift-off and now ramps. Pedal faults explicitly
clear the ramp state before returning zero; the pedal limp policy is unchanged.
BMS integration is unchanged.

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

## Drive lift-off down-ramp

throtrampdown (new saved ID 166) limits reductions of positive drive torque
in either selected travel direction. Its units match throtramp/regenramp:
normalized torque percentage points per 10 ms, not Nm or percent of the current
request. Default 10; zero disables. Unlike throtramp, it is not bypassed above
throtramprpm. Example: 1 drops a 20% drive request to zero in about 200 ms;
band easing can make the last few percentage points slower.

When lift-off requests negative torque, drive first ramps to zero without
retaining a hidden positive state. On the next tick the existing regenramp
builds negative torque. It does not introduce a second integrator or change
the existing negative-torque ramp rates. Brake input cancels positive drive
immediately; brake regen still follows native regen ramping and band easing.
Pedal faults, Run/direction resets, and voltage/current/speed/temperature limits
override the lift-off ramp. Limited output is fed back into the same state.

Setting throtrampdown to zero disables only the drive down-ramp; band easing
continues if configured. All new builds retain automatic Git version stamping.
Tests exercise the actual physical-pedal fault and valid-zero paths in addition
to request-level steps and high-rpm behavior.
