# axpy

[Open the diagram](axpy.frog)

With x = [2, 3], y = [4, 5], alpha = 2, Run displays result = [8, 11].

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[2],"values":["2","3"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[2],"values":["4","5"]} ``
- `` input-alpha `` (`` f64 ``) = `` 2 ``

## What to check

- `` result `` (`` array<f64> ``) = `` [8,11] ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.blas.axpy.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.blas.axpy ``
