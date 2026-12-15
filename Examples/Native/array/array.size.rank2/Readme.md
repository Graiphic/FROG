# Read both Array dimensions

[Open the diagram](main.frog)

Array Size returns one dimension per axis for rank two, independently from its total element count.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-array `` (`` f64 ``) = `` {"shape":[2,3],"values":["1","2","3","4","5","6"]} ``

## What to check

- `` result `` (`` array<i32> ``) = `` [2,3] ``  
  Exact match

## Reference

- Example `` array.size.rank2 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` array.size ``
