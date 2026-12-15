# Recover a typed value from flattened Variant bytes

[Open the diagram](binary-roundtrip.frog)

Box the I32 value 42. Carry its type descriptor alongside the bytes through the decoder. An I32 specimen of zero selects the output type and the recovered value is 42.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` value `` (`` i32 ``) = `` 42 ``
- `` specimen `` (`` i32 ``) = `` 0 ``

## What to check

- `` recovered `` (`` i32 ``) = `` 42 ``  
  Exact match

## Reference

- Example `` variant.binary-roundtrip ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` variant.to_flattened_bytes ``, `` variant.from_flattened_bytes ``, `` variant.to_variant ``, `` variant.to_data ``
