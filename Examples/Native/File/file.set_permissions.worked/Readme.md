# Allow writes to a copy

[Open the diagram](rendre-une-copie-accessible-en-ecriture.frog)

On Windows, inspect permission bit 128 on a disposable working copy.

## Try it

Use absolute paths and disposable data in a writable practice folder. Run a copy in Studio. Inspect the file and error output.

## Saved controls and constants

- `` Working path `` (`` path ``) = `` "" ``
- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-permissions `` (`` i16 ``) = `` 128 ``

## What to check

- `` error out `` [`` error_out ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match

Values depending on the selected file or drive can vary. Use the specified fixture for a repeatable comparison.

## Reference

- Example `` file.set_permissions.worked ``
- Profile `` studio-draft ``
- Mode `` interactive ``
- Backends `` simulation ``
- Palette `` file.set_permissions ``
