# Matrix Exp

[Open the diagram](matrix_exp.frog)

Compute the exponential of the matrix as a whole.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` f64 ``) = `` {"shape":[2,2],"values":["0","1","0","0"]} ``

## What to check

- `` result `` (`` array<f64,rank=2> ``) = `` {"elements":[1,1,0,1],"shape":[2,2]} ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.matrix_exp.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.matrix_exp ``
