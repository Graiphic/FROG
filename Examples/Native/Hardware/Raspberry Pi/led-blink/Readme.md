# GPIO — Blink an LED three times

[Open the diagram](Raspberry%20Pi%20LED%20Blink.frog)

Use a For Loop to invert a digital output every second and release the line after six changes.

## Before you run

In DAQ the FROG runs on the PC. Select a virtual GPIO device or a paired Pi in the session reference. In Embedded mode the FROG runs on the Pi or in the ARM64 project VM. Bind the LED output to the chosen device before Run.

## Try it

Use the LED alias with an active-high output that is off when idle. Start with a virtual GPIO output. For a hardware test, use only a prepared LED test output. The loop starts with false, inverts the value, writes it and waits one second. A single activation gives three on and off cycles. Check I/O error after the last interval. Stop the session before changing the profile.
