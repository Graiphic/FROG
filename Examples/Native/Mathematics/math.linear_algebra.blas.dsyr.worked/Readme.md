# dsyr

[Open the diagram](dsyr.frog)

Add the outer product of [0, 3] with itself to the identity. The second diagonal entry becomes 10.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[2],"values":["0","3"]} ``
- `` input-a `` (`` f64 ``) = `` {"shape":[2,2],"values":["1","0","0","1"]} ``
- `` input-alpha `` (`` f64 ``) = `` 1 ``
- `` input-matrix_a_type `` (`` i32 ``) = `` 3 ``

## What to check

- `` result `` (`` array<f64,rank=2> ``) = `` {"elements":[1,0,0,10],"shape":[2,2]} ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.blas.dsyr.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.blas.dsyr ``
