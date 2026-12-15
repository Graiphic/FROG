# Variant retains an exact I64

[Open the diagram](main.frog)

Boxing owns an immutable typed value. Variant To Data extracts one envelope only when its type specimen matches exactly. It must not route I64 through F64.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-data `` (`` i64 ``) = `` 9007199254740993 ``
- `` specimen `` (`` i64 ``) = `` 0 ``

## What to check

- `` result `` (`` i64 ``) = `` 9007199254740993 ``  
  Exact match

## Reference

- Example `` variant.exact-i64-roundtrip ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` variant.to_variant ``, `` variant.to_data ``
