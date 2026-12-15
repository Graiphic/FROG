# Set sharing for an open file

[Open the diagram](fixer-le-partage-d-un-fichier-ouvert.frog)

Trace the read-only handle through the sharing operation and close it.

## Try it

Use absolute paths and disposable data in a writable practice folder. Check the file and error output with the simulation runner. Studio cannot run Open File in this diagram.

## Saved controls and constants

- `` Working copy `` (`` path ``) = `` "" ``
- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-mode `` (`` u16 ``) = `` 0 ``
- `` input-access `` (`` u32 ``) = `` 1 ``

## What to check

- `` error out `` [`` error_out ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match

Values depending on the selected file or drive can vary. Use the specified fixture for a repeatable comparison.

## Reference

- Example `` file.deny_access.worked ``
- Profile `` studio-draft ``
- Mode `` interactive ``
- Backends `` simulation ``
- Palette `` file.deny_access ``, `` file.open ``, `` file.close ``
