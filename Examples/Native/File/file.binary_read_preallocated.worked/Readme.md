# Read three bytes into a buffer

[Open the diagram](lire-trois-octets-dans-un-tampon.frog)

Use a copy containing the three ASCII digits 123. Inspect the buffer and count.

## Try it

Use absolute paths and disposable data in a writable practice folder. Check the file and error output with the simulation runner. Studio cannot run Open File in this diagram.

## Saved controls and constants

- `` Working copy `` (`` path ``) = `` "" ``
- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-data `` (`` u8 ``) = `` {"shape":[3],"values":["0","0","0"]} ``
- `` input-byte_order `` (`` u16 ``) = `` 1 ``
- `` input-access `` (`` u32 ``) = `` 1 ``

## What to check

- `` error out `` [`` error_out ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match
- `` Count `` [`` count ``] (`` i32 ``) = `` 3 ``  
  Exact match

Values depending on the selected file or drive can vary. Use the specified fixture for a repeatable comparison.

## Reference

- Example `` file.binary_read_preallocated.worked ``
- Profile `` studio-draft ``
- Mode `` interactive ``
- Backends `` simulation ``
- Palette `` file.binary_read_preallocated ``, `` file.open ``, `` file.close ``
