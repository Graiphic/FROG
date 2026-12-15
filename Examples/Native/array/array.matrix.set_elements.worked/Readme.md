# Set Matrix Elements

[Open the diagram](set_elements.frog)

Replace the value 6 at row 1 and column 2 with 42. The other eight cells are unchanged.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-matrix `` (`` f64 ``) = `` {"shape":[3,3],"values":["1","2","3","4","5","6","7","8","9"]} ``
- `` input-row_indices `` (`` i32 ``) = `` 1 ``
- `` input-column_indices `` (`` i32 ``) = `` 2 ``
- `` input-elements `` (`` f64 ``) = `` 42 ``

## What to check

- `` result `` (`` array<f64,rank=2> ``) = `` {"elements":[1,2,3,4,5,42,7,8,9],"shape":[3,3]} ``  
  Exact match

## Reference

- Example `` array.matrix.set_elements.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` array.matrix.set_elements ``
