# Transpose a 2 × 3 Array

[Open the diagram](main.frog)

A two-dimensional Array is distinct from the Matrix type. Transpose swaps the two dimensions and preserves every exact element in row-major order.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-array `` (`` i32 ``) = `` {"shape":[2,3],"values":["1","2","3","4","5","6"]} ``

## What to check

- `` result `` (`` array<i32,rank=2> ``) = `` {"shape":[3,2],"elements":[1,4,2,5,3,6]} ``  
  Exact match

## Reference

- Example `` array.transpose.rectangular ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` array.transpose_2d ``
