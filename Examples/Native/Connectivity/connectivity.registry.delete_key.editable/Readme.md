# Edit only — Delete a sample registry subkey

[Open the diagram](delete_key.frog)

Identify the child path relative to the parent key before cleanup.

## Try it

Edit only. Move a node on a copy, save and reopen it. Check the types, values and connections. No Run is required.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` open_key-subkey `` (`` string ``) = `` "Software\\ExerciceFROG" ``
- `` delete_key-subkey `` (`` string ``) = `` "Essai" ``

## What to check

Compare the reopened drawing with the original. Check each connection and the saved data types.

## Reference

- Example `` connectivity.registry.delete_key.editable ``
- Profile `` studio-draft ``
- Mode `` persistence ``
- Backends editor only
- Palette `` connectivity.registry.delete_key ``, `` connectivity.registry.open_key ``, `` connectivity.registry.close_key ``
