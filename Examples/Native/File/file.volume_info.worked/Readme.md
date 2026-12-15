# Check volume capacity

[Open the diagram](examiner-la-capacite-du-volume-d-un-releve.frog)

Compare free bytes with total capacity on the volume holding the sample file.

## Try it

Use absolute paths and disposable data in a writable practice folder. Run a copy in Studio. Inspect the file and error output.

## Saved controls and constants

- `` Working path `` (`` path ``) = `` "" ``
- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``

## What to check

- `` error out `` [`` error_out ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match

Values depending on the selected file or drive can vary. Use the specified fixture for a repeatable comparison.

## Reference

- Example `` file.volume_info.worked ``
- Profile `` studio-draft ``
- Mode `` interactive ``
- Backends `` simulation ``
- Palette `` file.volume_info ``
