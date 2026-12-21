# Read a game controller

[Open the diagram](acquire_input_data.frog)

Read the first available controller and close its reference.

## Try it

Use a disposable local version store and its work folder with permission for exercice.frog. Changes can modify the reserved file and local history. Check the status message and final error. Open Project and Close Project delimit the session.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` initialize_joystick-device_index `` (`` i32 ``) = `` 0 ``

## What to check

Compare the reopened drawing with the original. Check each connection and the saved data types.

## Reference

- Example `` connectivity.input_device.acquire_input_data.editable ``
- Profile `` studio-draft ``
- Mode `` persistence ``
- Backends `` native-fast ``
- Palette `` connectivity.input_device.acquire_input_data ``, `` connectivity.input_device.initialize_joystick ``, `` connectivity.input_device.close_input_device ``
