# Decode a measurement from a frame

[Open the diagram](decoder-la-trame.frog)

The first eight bytes encode 12.5 in network order. Byte 165 belongs to the next field.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-data_bytes `` (`` u8 ``) = `` {"shape":[9],"values":["64","41","0","0","0","0","0","0","165"]} ``
- `` input-type `` (`` f64 ``) = `` 0 ``
- `` input-includes_size `` (`` bool ``) = `` false ``

## What to check

- `` Value `` [`` value ``] (`` f64 ``) = `` 12.5 ``  
  Exact match
- `` Bytes left `` [`` remainder ``] (`` array<u8> ``) = `` [165] ``  
  Exact match
- `` error out `` [`` error_out ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match

## Reference

- Example `` numeric.data_manipulation.unflatten_from_byte_array.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.data_manipulation.unflatten_from_byte_array ``
