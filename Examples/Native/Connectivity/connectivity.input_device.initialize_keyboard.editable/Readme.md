# Identify a keyboard

[Open the diagram](initialize_keyboard.frog)

Compter les périphériques du type choisi dans l’inventaire, puis examiner la référence device_id de l’initialisation.

## Try it

Use an active Windows desktop. Query devices before initializing index zero. Check the count and the final error after Close Input Device.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``

## What to check

Compare the reopened drawing with the original. Check each connection and the saved data types.

## Reference

- Example `` connectivity.input_device.initialize_keyboard.editable ``
- Profile `` studio-draft ``
- Mode `` persistence ``
- Backends `` native-fast ``
- Palette `` connectivity.input_device.initialize_keyboard ``, `` connectivity.input_device.query_input_devices ``, `` connectivity.input_device.close_input_device ``
