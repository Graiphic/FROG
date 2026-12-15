# trsm

[Open the diagram](trsm.frog)

With a = 2 x 2 array, x = 2 x 2 array, alpha = 1, Run displays result = 2 x 2 array.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` f64 ``) = `` {"shape":[2,2],"values":["2","0","0","3"]} ``
- `` input-x `` (`` f64 ``) = `` {"shape":[2,2],"values":["2","0","0","3"]} ``
- `` input-alpha `` (`` f64 ``) = `` 1 ``

## What to check

- `` result `` (`` array<f64,rank=2> ``) = `` {"elements":[1,0,0,1],"shape":[2,2]} ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.blas.trsm.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.blas.trsm ``
