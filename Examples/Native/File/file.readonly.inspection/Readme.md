# Read file position and size

[Open the diagram](inspection.frog)

Open a nonempty file read-only. Move one byte and compare position with size.

## Try it

Use absolute paths and disposable data in a writable practice folder. Check the file and error output with the simulation runner. Studio cannot run Open File in this diagram.

## Saved controls and constants

- `` File to inspect `` (`` path ``) = `` "" ``
- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` read-only `` (`` u32 ``) = `` 1 ``
- `` offset `` (`` i64 ``) = `` 1 ``
- `` from-start `` (`` u16 ``) = `` 0 ``

## What to check

- `` Position `` [`` position ``] (`` i64 ``) = `` 1 ``  
  Exact match
- `` Has data `` [`` nonempty-result ``] (`` bool ``) = `` true ``  
  Exact match
- `` Folder `` [`` directory ``] (`` bool ``) = `` false ``  
  Exact match
- `` error out `` [`` error-out ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"status":false,"code":0,"source":""} ``  
  Exact match

Values depending on the selected file or drive can vary. Use the specified fixture for a repeatable comparison.

## Reference

- Example `` file.readonly.inspection ``
- Profile `` studio-draft ``
- Mode `` interactive ``
- Backends `` simulation ``
- Palette `` file.get_position ``, `` file.open ``, `` file.set_position ``, `` file.close ``, `` file.get_size ``, `` file.info ``
