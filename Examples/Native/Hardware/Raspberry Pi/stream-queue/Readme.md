# Stream — Queue one block

[Open the diagram](Raspberry%20Pi%20Stream%20queued%20generation.frog)

Configure a buffer, queue a block of four U32 samples and release the stream.

## Before you run

To practice without a board, open this FROG outside a project. Select DAQ (PC) and Raspberry Pi Virtual, then click Run. The software stream runs locally. A GPIO task cannot supply a stream. For a connected test, select a paired Raspberry Pi with stream support. To run on the Pi itself, choose the ARM64 deployment compiler and Raspberry Pi Target.

## Try it

Use the software stream profile. The diagram allocates two blocks of capacity, sets a 25 ms period and submits four U32 samples. Samples accepted should read 4 and Stream error should stay off. Release frees the task and discards the queued block. Try this before the continuous stream example with Start and Stop.
