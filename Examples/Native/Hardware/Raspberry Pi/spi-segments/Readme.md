# SPI — Transfer three segments

[Open the diagram](Raspberry%20Pi%20SPI%20segmented%20transfer.frog)

Configure the bus and exchange seven bytes across three segments.

## Before you run

Choose Embedded and a Raspberry Pi Target with the required peripheral. The supplied ARM64 project VM models GPIO only. Use spi-virtual-segments.json as reference data for a matching test fixture.

## Try it

Map Sensor to a compatible SPI peripheral. Check its limits first. The diagram uses mode 3, 8 bits per word and a requested speed of 1 MHz. The reference fixture applies 750 kHz and exchanges seven bytes. With that fixture, expect [160, 161, 162, 204, 187] in the receive buffer. Compare the result with your device settings.

## Included files

- [spi-virtual-segments.json](spi-virtual-segments.json)
