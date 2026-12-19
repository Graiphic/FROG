# Board health — Check supply voltage and temperatures

[Open the diagram](Raspberry%20Pi%20Board%20Health.frog)

Read the input voltage and the temperatures of the processor and power controller on a Raspberry Pi 5.

## Before you run

Choose a target with board telemetry for measured values. For a local preview on the PC, use board-health.json as simulated input. The GPIO project VM does not expose board sensors.

## Try it

Choose a Raspberry Pi 5 that provides board telemetry. No external wiring is needed. Run takes one snapshot. Read Supply in volts and SoC and PMIC in degrees Celsius. Check the error light beside each value. When a light is on, ignore that reading and check access to the corresponding sensor. The other two readings remain independent. Wait at least 100 ms before checking for a fresh sample. Use Highlight to follow each measurement and its own error output. Stop ends the session.

## Included files

- [board-health.json](board-health.json)
