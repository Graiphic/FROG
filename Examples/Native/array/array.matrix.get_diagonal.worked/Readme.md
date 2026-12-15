# Get Matrix Diagonal

[Open the diagram](get_diagonal.frog)

Read the main diagonal of a 3 by 3 matrix as a column containing 1, 5 and 9.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-matrix `` (`` f64 ``) = `` {"shape":[3,3],"values":["1","2","3","4","5","6","7","8","9"]} ``
- `` input-diagonal `` (`` i32 ``) = `` 0 ``
- `` input-column `` (`` i32 ``) = `` 0 ``

## What to check

- `` diagonal_values `` (`` array<f64,rank=2> ``) = `` {"elements":[1,5,9],"shape":[3,1]} ``  
  Exact match

## Reference

- Example `` array.matrix.get_diagonal.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` array.matrix.get_diagonal ``
