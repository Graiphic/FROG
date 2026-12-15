# Flatten To Byte Array

[Open the diagram](flatten_to_byte_array.frog)

Flatten the U16 value 258 in big-endian order. The two bytes are 1 then 2.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-anything `` (`` u16 ``) = `` 258 ``
- `` input-prepend_size `` (`` bool ``) = `` false ``

## What to check

- `` data_bytes `` (`` array<u8> ``) = `` [1,2] ``  
  Exact match
- `` error_out `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match

## Reference

- Example `` numeric.data_manipulation.flatten_to_byte_array.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.data_manipulation.flatten_to_byte_array ``
