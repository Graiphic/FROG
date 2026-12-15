# Copy a measurement file

[Open the diagram](copier-une-mesure.frog)

Use a disposable source file and a new destination. Compare both copies.

## Try it

Use absolute paths and disposable data in a writable practice folder. Run a copy in Studio. Inspect the file and error output.

## Saved controls and constants

- `` Source path `` (`` path ``) = `` "" ``
- `` Target path `` (`` path ``) = `` "" ``
- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-overwrite `` (`` bool ``) = `` false ``

## What to check

- `` error out `` [`` error_out ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match

Values depending on the selected file or drive can vary. Use the specified fixture for a repeatable comparison.

## Reference

- Example `` file.copy.worked ``
- Profile `` studio-draft ``
- Mode `` interactive ``
- Backends `` simulation ``
- Palette `` file.copy ``
