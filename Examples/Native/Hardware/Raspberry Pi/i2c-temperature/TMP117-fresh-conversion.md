# Raspberry Pi — Read a TMP117 temperature

This example uses the `Instruments` I²C alias and a TMP117 at address `0x48`. It requires a Raspberry Pi Target package and a service that support cooperative scans. Configure the sensor for continuous conversion before running the diagram.

## Run and check the result

1. With the Pi off, connect the TMP117 breakout to the Pi I²C bus using SDA, SCL, 3.3 V and GND. Verify the breakout supply, pull-ups and address setting against its schematic.
2. Enable the controller, map it to `Instruments` in the Pi target profile and select Raspberry Pi Target in Studio. Run a working copy of the example.
3. Check that the lower twelve bits of **Device ID register** equal `0x117`. Wait for **Sample valid** and compare **Temperature (°C)** to a reference thermometer at a stable temperature. The relationship is 128 counts per degree Celsius.
4. Repeat the measurement at a second stable temperature. Note the sensor settings and the reference uncertainty. Press **Stop** while the diagram is waiting for a conversion, then check that the next Run can open the same device.

The diagram opens the I²C device once, polls for Data Ready, checks the device ID and releases the device. It requests a 10 ms pause between reads, with a 1.5 s polling budget and at most 151 reads. It stops retrying after an I²C error or when the device ID or operating mode is incompatible.

- **Sample valid** indicates that the temperature and observation tick are available.
- **Observation tick (ms)** is a 32-bit reading of the target’s monotonic clock taken after the successful I²C read. It wraps every 2³² ms and carries no calendar date.
- **Timed out** is the intended result when the sensor remains in continuous mode and does not provide a usable conversion within the polling budget.
- **I2C error**, **Device ID register**, **Configuration register** and **Signed raw code (counts)** support diagnosis. The temperature displays −256 °C when **Sample valid** is off.
