# Edit only — Inspect a registry key

[Open the diagram](query_key_info.frog)

Find the sample key path and trace its reference to Close Key.

## Try it

Edit only. Move a node on a copy, save and reopen it. Check the types, values and connections. No Run is required.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` open_key-subkey `` (`` string ``) = `` "Software\\ExerciceFROG" ``

## What to check

Compare the reopened drawing with the original. Check each connection and the saved data types.

## Reference

- Example `` connectivity.registry.query_key_info.editable ``
- Profile `` studio-draft ``
- Mode `` persistence ``
- Backends editor only
- Palette `` connectivity.registry.query_key_info ``, `` connectivity.registry.open_key ``, `` connectivity.registry.close_key ``
