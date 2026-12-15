# Edit only — Write a registry value

[Open the diagram](write_value_simple.frog)

Identify the target key, value name and sample payload.

## Try it

Edit only. Move a node on a copy, save and reopen it. Check the types, values and connections. No Run is required.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` create_key-subkey `` (`` string ``) = `` "Software\\ExerciceFROG" ``
- `` write_value_simple-value `` (`` string ``) = `` "Unité" ``
- `` write_value_simple-string_binary_data `` (`` string ``) = `` "mV" ``

## What to check

Compare the reopened drawing with the original. Check each connection and the saved data types.

## Reference

- Example `` connectivity.registry.write_value_simple.editable ``
- Profile `` studio-draft ``
- Mode `` persistence ``
- Backends editor only
- Palette `` connectivity.registry.write_value_simple ``, `` connectivity.registry.create_key ``, `` connectivity.registry.close_key ``
