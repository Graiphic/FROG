# Edit only — List registry values

[Open the diagram](enum_values_simple.frog)

Locate the names associated with the selected key.

## Try it

Edit only. Move a node on a copy, save and reopen it. Check the types, values and connections. No Run is required.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` open_key-subkey `` (`` string ``) = `` "Software\\ExerciceFROG" ``

## What to check

Compare the reopened drawing with the original. Check each connection and the saved data types.

## Reference

- Example `` connectivity.registry.enum_values_simple.editable ``
- Profile `` studio-draft ``
- Mode `` persistence ``
- Backends editor only
- Palette `` connectivity.registry.enum_values_simple ``, `` connectivity.registry.open_key ``, `` connectivity.registry.query_key_info ``, `` connectivity.registry.close_key ``
