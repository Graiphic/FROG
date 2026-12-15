# Get Matrix Elements

[Open the diagram](get_elements.frog)

Read row 1 and column 2 of a zero-indexed matrix. Two scalar indices select the scalar 6.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-matrix `` (`` f64 ``) = `` {"shape":[3,3],"values":["1","2","3","4","5","6","7","8","9"]} ``
- `` input-row_indices `` (`` i32 ``) = `` 1 ``
- `` input-column_indices `` (`` i32 ``) = `` 2 ``

## What to check

- `` elements `` (`` f64 ``) = `` 6 ``  
  Exact match

## Reference

- Example `` array.matrix.get_elements.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` array.matrix.get_elements ``
