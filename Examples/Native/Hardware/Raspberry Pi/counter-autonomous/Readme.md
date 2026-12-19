# Run a standalone counter

[Open the diagram](Pi%20button%20and%20counter.frog)

Deploy a software counter and monitor the same instance in Studio and in a browser.

## Before you run

Keep Pi button and counter.pi-io.json beside the diagram for feedback and timing. The local preview runs on the PC. Choose Embedded and a compatible ARM64 target for standalone deployment.

## Try it

Start in Raspberry Pi Virtual to try Button, Running, LED and Count. For standalone operation, select a paired Pi, build the ARM64 package and deploy it with automatic startup. Set Period (ms) to 100. Use the web panel controls and compare Count and LED in both clients. Reboot the Pi and confirm that Studio and the browser reconnect to the same new application instance. The button and LED in this example are front-panel widgets.

## Included files

- [Pi button and counter.pi-io.json](Pi%20button%20and%20counter.pi-io.json)
