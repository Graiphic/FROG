# I2C — Read a TMP117 temperature

[Open the diagram](Raspberry%20Pi%20%E2%80%94%20Read%20a%20TMP117%20temperature.frog)

Check the sensor identity and display a fresh temperature in degrees Celsius.

## Before you run

For embedded operation, select the ARM64 compiler and a compatible target in Studio. The diagram runs on the target. Use the specified hardware for the measurements in this example.

## Try it

Open the Instruments I2C controller, verify the TMP117 identity and wait for a fresh conversion. Check Sample valid, then read the signed raw code, temperature and observation tick. Compare to a reference thermometer. Stop during a wait and check that another Run can open the same device.

## Included files

- [TMP117-fresh-conversion.md](TMP117-fresh-conversion.md)
