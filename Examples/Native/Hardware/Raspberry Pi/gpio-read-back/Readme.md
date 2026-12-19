# GPIO — Write and read back an output

[Open the diagram](Raspberry%20Pi%20GPIO%20read-back.frog)

Reserve a GPIO line, set its logical level, read it back and release the line.

## Before you run

For DAQ, run on the PC. Select the device in the session reference. Use a virtual device only when the task supports its simulated signals. For embedded operation, select the ARM64 compiler and a compatible target in Studio. The diagram runs on the target. Use the specified hardware for the measurements in this example.

## Try it

Map the Led alias to an authorized test line in the GPIO profile. Run on the Pi or use DAQ on Windows. Toggle Requested level and confirm that Read-back level follows and I/O error stays off. Stop and run again to check that the line was released.
