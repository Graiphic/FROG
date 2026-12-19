# Connected DAQ — Read stream statistics

[Open the diagram](Raspberry%20Pi%20DAQ%20-%20Stream%20statistics.frog)

Acquire three blocks and report the last block's mean and the buffer counters.

## Before you run

To practice without a board, open this FROG outside a project. Select DAQ (PC) and Raspberry Pi Virtual, then click Run. The software stream runs locally. A GPIO task cannot supply a stream. For a connected test, select a paired Raspberry Pi with stream support. To run on the Pi itself, choose the ARM64 deployment compiler and Raspberry Pi Target.

## Try it

Use the software stream profile. The diagram configures four U32 samples per block at 25 ms, starts the stream, waits 120 ms and reads three blocks. The third block starts at index 8 and contains 8, 9, 10 and 11. Last block mean should read 9.5, Blocks read should read 3, Overruns should read 0 and Stream error should stay off. The number of produced blocks depends on scheduling. The diagram stops and releases the task. For the connected test, disconnect supervision and compare the reported state after reconnecting.
