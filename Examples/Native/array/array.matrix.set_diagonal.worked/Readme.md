# Set Matrix Diagonal

[Open the diagram](set_diagonal.frog)

Replace the entire main diagonal of a 3 by 3 matrix with zero.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-matrix `` (`` f64 ``) = `` {"shape":[3,3],"values":["1","2","3","4","5","6","7","8","9"]} ``
- `` input-diagonal `` (`` i32 ``) = `` 0 ``
- `` input-column `` (`` i32 ``) = `` 0 ``
- `` input-diagonal_values `` (`` f64 ``) = `` 0 ``

## What to check

- `` result `` (`` array<f64,rank=2> ``) = `` {"elements":[0,2,3,4,0,6,7,8,0],"shape":[3,3]} ``  
  Exact match

## Reference

- Example `` array.matrix.set_diagonal.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` array.matrix.set_diagonal ``
