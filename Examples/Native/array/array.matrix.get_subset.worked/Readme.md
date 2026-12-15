# Get Matrix Subset

[Open the diagram](get_subset.frog)

Extract rows 1 through 2 and columns 0 through 1. Both upper bounds are inclusive.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-matrix `` (`` f64 ``) = `` {"shape":[3,3],"values":["1","2","3","4","5","6","7","8","9"]} ``
- `` input-row `` (`` i32 ``) = `` 1 ``
- `` input-column `` (`` i32 ``) = `` 0 ``
- `` input-rows `` (`` i32 ``) = `` 2 ``
- `` input-columns `` (`` i32 ``) = `` 1 ``

## What to check

- `` result `` (`` array<f64,rank=2> ``) = `` {"elements":[4,5,7,8],"shape":[2,2]} ``  
  Exact match

## Reference

- Example `` array.matrix.get_subset.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` array.matrix.get_subset ``
