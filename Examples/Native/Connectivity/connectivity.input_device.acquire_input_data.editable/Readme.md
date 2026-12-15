# Edit only — Read a game controller

[Open the diagram](acquire_input_data.frog)

Trace device index 0 from initialization to the axes and buttons.

## Try it

Edit only. Move a node on a copy, save and reopen it. Check the types, values and connections. No Run is required.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` initialize_joystick-device_index `` (`` i32 ``) = `` 0 ``

## What to check

Compare the reopened drawing with the original. Check each connection and the saved data types.

## Reference

- Example `` connectivity.input_device.acquire_input_data.editable ``
- Profile `` studio-draft ``
- Mode `` persistence ``
- Backends editor only
- Palette `` connectivity.input_device.acquire_input_data ``, `` connectivity.input_device.initialize_joystick ``, `` connectivity.input_device.close_input_device ``
