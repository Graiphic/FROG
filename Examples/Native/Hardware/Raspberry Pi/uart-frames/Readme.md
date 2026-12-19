# UART — Read a delimited frame

[Open the diagram](Raspberry%20Pi%20UART%20framed%20exchange.frog)

Send a byte sequence and assemble a response received in fragments.

## Before you run

For embedded operation, select the ARM64 compiler and a compatible target in Studio. The diagram runs on the target. Use the specified hardware for the measurements in this example.

## Try it

Map Bench to a test port with a peer that returns the response in two fragments. The FROG opens at 9,600 baud, configures 19,200 baud in 8N1 mode and waits for CR LF. In the reference scenario, expect 3 bytes accepted for transmission and [65, 66, 13, 10] received. Check that a timeout with an incomplete frame preserves the bytes already received and that Stop releases the port.
