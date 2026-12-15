# drotm

[Open the diagram](drotm.frog)

Use the expanded modified Givens matrix for (3,4) to rotate the vector. The two components become 6.25 and 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[1],"values":["3"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[1],"values":["4"]} ``
- `` input-rotation_matrix `` (`` f64 ``) = `` {"shape":[2,2],"values":["0.75","1","-1","0.75"]} ``
- `` input-rotation_matrix_flag `` (`` i32 ``) = `` 1 ``

## What to check

- `` x_out `` (`` array<f64> ``) = `` [6.25] ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12
- `` y_out `` (`` array<f64> ``) = `` [0] ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.blas.drotm.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.blas.drotm ``
