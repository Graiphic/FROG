# Variant preserves an Array shape

[Open the diagram](main.frog)

Boxing and unboxing retain the complete rank-two I64 Array shape and row-major values, including an integer above 2^53. The type specimen contributes its schema, not its value.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-data `` (`` i64 ``) = `` {"shape":[2,2],"values":["1","9007199254740993","-4","7"]} ``
- `` specimen `` (`` i64 ``) = `` {"shape":[0,0],"values":[]} ``

## What to check

- `` result `` (`` array<i64,rank=2> ``) = `` {"shape":[2,2],"elements":[1,9007199254740993,-4,7]} ``  
  Exact match

## Reference

- Example `` variant.rank2-roundtrip ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` variant.to_variant ``, `` variant.to_data ``
