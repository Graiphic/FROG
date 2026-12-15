# Truncate a new file to two bytes

[Open the diagram](tronquer.frog)

Write FROG to a new file, flush the buffer and truncate it to FR.

## Try it

Use absolute paths and disposable data in a writable practice folder. Check the file and error output with the simulation runner. Studio cannot run Close File in this diagram.

## Saved controls and constants

- `` Base name `` (`` path ``) = `` "" ``
- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` content `` (`` string ``) = `` "FROG" ``
- `` length `` (`` i64 ``) = `` 2 ``
- `` no-confirmation `` (`` bool ``) = `` false ``

## What to check

- `` Readback `` [`` text-read ``] (`` string ``) = `` "FR" ``  
  Exact match
- `` error out `` [`` error-out ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"status":false,"code":0,"source":""} ``  
  Exact match

Values depending on the selected file or drive can vary. Use the specified fixture for a repeatable comparison.

## Reference

- Example `` file.reserve.write.truncate ``
- Profile `` studio-draft ``
- Mode `` interactive ``
- Backends `` simulation ``
- Palette `` file.set_size ``, `` file.create_incrementing ``, `` file.text_write ``, `` file.flush ``, `` file.close ``, `` file.text_read ``, `` file.delete ``
