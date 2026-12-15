# Edit only — Delete a sample registry value

[Open the diagram](delete_value.frog)

Locate the sample name within the open key and follow the error path.

## Try it

Edit only. Move a node on a copy, save and reopen it. Check the types, values and connections. No Run is required.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` open_key-subkey `` (`` string ``) = `` "Software\\ExerciceFROG" ``
- `` delete_value-value `` (`` string ``) = `` "Unité" ``

## What to check

Compare the reopened drawing with the original. Check each connection and the saved data types.

## Reference

- Example `` connectivity.registry.delete_value.editable ``
- Profile `` studio-draft ``
- Mode `` persistence ``
- Backends editor only
- Palette `` connectivity.registry.delete_value ``, `` connectivity.registry.open_key ``, `` connectivity.registry.close_key ``
