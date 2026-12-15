# Edit only — Read a registry value

[Open the diagram](read_value_simple.frog)

Follow the sample name from the key to its value output.

## Try it

Edit only. Move a node on a copy, save and reopen it. Check the types, values and connections. No Run is required.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` open_key-subkey `` (`` string ``) = `` "Software\\ExerciceFROG" ``
- `` read_value_simple-value `` (`` string ``) = `` "Unité" ``

## What to check

Compare the reopened drawing with the original. Check each connection and the saved data types.

## Reference

- Example `` connectivity.registry.read_value_simple.editable ``
- Profile `` studio-draft ``
- Mode `` persistence ``
- Backends editor only
- Palette `` connectivity.registry.read_value_simple ``, `` connectivity.registry.open_key ``, `` connectivity.registry.close_key ``
