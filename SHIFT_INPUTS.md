# Active-low shifter input audit

The digital-I/O abstraction is active, including on the pullup-gear branch.
The unsuccessful experiment was use of the STM32's internal pull-ups through
the board's input voltage divider. The final branch uses external pull-ups.

## Live path

1. ConfigureVariantIO configures the DIG_IO_LIST at startup, including
   fwd_in on PB4 and rev_in on PB3 as floating inputs.
2. Param::Change runs at startup after parameter loading and when parameters
   change. UpdateDirPins selects INPUT_FLT_INV only for dirmode=5, restoring
   INPUT_FLT for every other direction mode.
3. The 10 ms task calls GetDigInputs. DigIo::Get reads GPIO and XORs its stored
   inversion flag. Physical requests are then ORed with active-high CAN requests.
4. The 100 ms task calls SelectDirection. A vehicle or shifter class supplying
   a gear takes priority. Otherwise dirmode=5 latches Forward/Reverse when the
   corresponding input is active; releasing both holds the last direction;
   activating both requests Neutral. Existing change interlocks still apply.

Do not remove UpdateDirPins or invert the already-combined din_forward/reverse:
either would change the input behavior, including interaction with CAN.

## Dependency cleanup

The pullup-gear submodule bump to cdee53039278f7b87878ac966d1d63850c65b525
was made during the earlier internal-pull-up experiment. At audit time GitHub
could not resolve it in the jsphuebner/libopeninv repository named by .gitmodules.
Master's existing 3a9c05946de6fab557ec099b9e47a48b946524c0 already implements
INPUT_FLT_INV, Configure, and the inverted Get used by the final shifter code.
This change carries over the final branch's executable shifter code, corrects
obsolete pull-up comments, and retains master's resolvable dependency.
It does not import the abandoned dependency bump or the old 2.40At2 version:
automatic Git build identification from master remains in use.

Run python3 tests/run_shift_input_tests.py after checking out submodules.
The harness compiles the actual pinned DigIo source and production pin setup,
input sampling and selection functions with GPIO stubs. It covers active-low
latching/Neutral, mode restoration, active-high CAN requests, gear-provider
priority and existing speed/brake/plug interlocks. It cannot test electrical
levels, scheduling or reproduce the hardware validation of the original branch.
