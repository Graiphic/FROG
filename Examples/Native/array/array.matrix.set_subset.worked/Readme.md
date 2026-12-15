# Set Matrix Subset

[Open the diagram](set_subset.frog)

Replace the center of a three-by-three matrix with 9 at zero-based row 1 and column 1.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-matrix `` (`` f64 ``) = `` {"shape":[3,3],"values":["1","2","3","4","5","6","7","8","9"]} ``
- `` input-row `` (`` i32 ``) = `` 1 ``
- `` input-column `` (`` i32 ``) = `` 1 ``
- `` input-subset `` (`` f64 ``) = `` 9 ``
- `` input-rows `` (`` i32 ``) = `` 1 ``
- `` input-columns `` (`` i32 ``) = `` 1 ``

## What to check

- `` result `` (`` array<f64,rank=2> ``) = `` {"elements":[1,2,3,4,9,6,7,8,9],"shape":[3,3]} ``  
  Exact match

## Reference

- Example `` array.matrix.set_subset.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` array.matrix.set_subset ``
