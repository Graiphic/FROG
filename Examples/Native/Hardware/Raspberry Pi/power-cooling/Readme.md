# Power and cooling — Check boot flags and fan speed

[Open the diagram](Raspberry%20Pi%20Power%20and%20Cooling.frog)

Read the supply current limit, PMIC reset flags, USB power status and cooling fan speed on a Raspberry Pi 5.

## Before you run

For embedded operation, select the ARM64 compiler and a compatible target in Studio. The diagram runs on the target. Use the specified hardware for the measurements in this example.

## Try it

Choose a paired Raspberry Pi 5 with board telemetry. No external wiring is needed. The current limit in mA is the rating reported at boot. Check Reset error before interpreting the raw PMIC reset flags. The USB indicators show the high current limit and any overcurrent at boot. Only use the RPM value when Fan error is off. A Pi without a fan sensor should report Fan error while other readings remain available. Enable Highlight to follow each independent error path.
