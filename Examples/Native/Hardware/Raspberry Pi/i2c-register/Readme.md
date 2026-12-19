# I2C — Read three bytes from a register

[Open the diagram](Raspberry%20Pi%20I2C%20register%20read.frog)

Write a register address and read three bytes in one I2C transaction.

## Before you run

Choose Embedded and a Raspberry Pi Target with the required peripheral. The supplied ARM64 project VM models GPIO only. Use i2c-virtual-registers.json as reference data for a matching test fixture.

## Try it

Map Bench to the I2C bus on the target. The diagram uses the 7-bit address 0x50. Select the address of the device on your bench. With the reference register contents, expect [254, 255, 0] and two completed messages. Check Close, Stop and whether the bus can be opened on the next run.

## Included files

- [i2c-virtual-registers.json](i2c-virtual-registers.json)
