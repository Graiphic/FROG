# dsyr2

[Open the diagram](dsyr2.frog)

Update the identity with xy transpose plus yx transpose for x = [0,2] and y = [0,3]. The second diagonal entry becomes 13.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[2],"values":["0","2"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[2],"values":["0","3"]} ``
- `` input-a `` (`` f64 ``) = `` {"shape":[2,2],"values":["1","0","0","1"]} ``
- `` input-alpha `` (`` f64 ``) = `` 1 ``
- `` input-matrix_a_type `` (`` i32 ``) = `` 3 ``

## What to check

- `` result `` (`` array<f64,rank=2> ``) = `` {"elements":[1,0,0,13],"shape":[2,2]} ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.blas.dsyr2.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.blas.dsyr2 ``
