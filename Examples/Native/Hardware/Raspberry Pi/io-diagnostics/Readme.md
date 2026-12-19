# GPIO diagnostics — Handle an I/O failure

[Open the diagram](Raspberry%20Pi%20GPIO%20-%20I-O%20diagnostics.frog)

Read a GPIO input and distinguish a low level from an open failure.

## Before you run

Keep this example on the PC to see the I32 error code and String source together. Select a virtual GPIO task in the DAQ session and change the Button input in Graiphic Hardware Manager. To read a physical input, select a paired Raspberry Pi with the same input alias.

## Try it

Map Button to an input in the test profile. Run with the input low and then high. Check Input level, confirm I/O error stays off and Error code is zero. In a working copy, replace Button with an alias absent from your profile, such as Missing. Check that Studio refuses the incompatible task before Run. Restore the Button alias. To test a busy input, reserve the line in a second session, run the example, release the line and verify the next run. This diagram only reads the GPIO line.
