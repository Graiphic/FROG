# Reshape Matrix

[Open the diagram](reshape.frog)

Resize a 2 by 3 matrix to 3 by 2. Preserve cells at their row and column coordinates, drop the third column and fill the additional row with zeros.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-matrix `` (`` f64 ``) = `` {"shape":[2,3],"values":["1","2","3","4","5","6"]} ``
- `` input-rows `` (`` i32 ``) = `` 3 ``
- `` input-columns `` (`` i32 ``) = `` 2 ``

## What to check

- `` result `` (`` array<f64,rank=2> ``) = `` {"elements":[1,2,4,5,0,0],"shape":[3,2]} ``  
  Exact match

## Reference

- Example `` array.matrix.reshape.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` array.matrix.reshape ``
