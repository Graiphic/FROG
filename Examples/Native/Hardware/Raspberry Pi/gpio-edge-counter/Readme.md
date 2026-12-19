# GPIO — Count button presses

[Open the diagram](Raspberry%20Pi%20GPIO%20-%20Button%20edge%20counter.frog)

Count rising edges on a GPIO input and drive an LED through a second alias.

## Before you run

The counter uses U32 for up to 100 polls. In DAQ, run on the PC and choose the GPIO device in the session reference. In Embedded mode, run on a paired Pi or in the ARM64 project VM with simulated GPIO. Use the same Button and LED aliases for each run.

## Try it

In the Pi profile, map Button to a rising-edge input with suitable polarity and debounce. Map LED to an output that returns to idle when released. The diagram checks for edges 100 times at about 50 ms intervals. Press the button three times during this window. Presses should read 3 and I/O error should stay off. The LED turns on at the first press and returns to idle at the end. Run again and use Stop to check that both lines are released. For remote GPIO, choose DAQ on Windows, keep the same aliases and repeat the presses.
