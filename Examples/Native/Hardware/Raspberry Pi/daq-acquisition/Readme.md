# Acquisition — Read blocks from an ADS1115

[Open the diagram](Raspberry%20Pi%20%E2%80%94%20Read%20blocks%20from%20an%20ADS1115.frog)

Choose an ADS1115 input channel, then read timestamped blocks of signed measurements.

## Before you run

For embedded operation, select the ARM64 compiler and a compatible target in Studio. The diagram runs on the target. Use the specified hardware for the measurements in this example.

## Try it

Start acquisition on AIN1 at a nominal 128 conversions/s. After a 500 ms wait, read one block and inspect the sample count, first voltage, observation time, first sample index and loss counters. The diagram stops and releases the task. Follow the worksheet to configure the ADC and verify the result.

## Included files

- [ADS1115-block-acquisition.md](ADS1115-block-acquisition.md)
- [ads1115.example.json](ads1115.example.json)
