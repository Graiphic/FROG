# gemv

[Open the diagram](gemv.frog)

With a = 2 x 2 array, x = [1, 2], y = [0, 0], alpha = 1, beta = 0, Run displays result = [5, 11].

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` f64 ``) = `` {"shape":[2,2],"values":["1","2","3","4"]} ``
- `` input-x `` (`` f64 ``) = `` {"shape":[2],"values":["1","2"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[2],"values":["0","0"]} ``
- `` input-alpha `` (`` f64 ``) = `` 1 ``
- `` input-beta `` (`` f64 ``) = `` 0 ``

## What to check

- `` result `` (`` array<f64> ``) = `` [5,11] ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.blas.gemv.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.blas.gemv ``
