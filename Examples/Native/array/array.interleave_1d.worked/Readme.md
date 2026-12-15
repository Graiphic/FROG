# Interleave 1D Arrays

[Open the diagram](interleave_1d.frog)

Interleave two three-element I32 arrays to obtain 1 through 6 in order.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-array_a `` (`` i32 ``) = `` {"shape":[3],"values":["1","3","5"]} ``
- `` input-array_b `` (`` i32 ``) = `` {"shape":[3],"values":["2","4","6"]} ``

## What to check

- `` result `` (`` array<i32> ``) = `` [1,2,3,4,5,6] ``  
  Exact match

## Reference

- Example `` array.interleave_1d.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` array.interleave_1d ``
