# PC-to-Pi stream — Pause and resume

[Open the diagram](Raspberry%20Pi%20Stream%20-%20Pause%20and%20resume.frog)

Let the Pi consume blocks at its own rate, pause the producer and observe recovery.

## Before you run

To practice without a board, open this FROG outside a project. Select DAQ (PC) and Raspberry Pi Virtual, then click Run. The software stream runs locally. A GPIO task cannot supply a stream. For a connected test, select a paired Raspberry Pi with stream support. To run on the Pi itself, choose the ARM64 deployment compiler and Raspberry Pi Target.

## Try it

The software profile consumes a block of four U32 samples every 25 ms. The producer sends [10, 11, 12, 13] at index 0, waits 250 ms, then resumes at index 4 with [100, 101, 102, 103]. Expect 2 accepted blocks, 2 consumed blocks, at least one underrun, last block index 4 and last value 103. The diagram stops and releases the task. This exercise pauses the producer in the diagram. Recovery from a network interruption is a separate test.
