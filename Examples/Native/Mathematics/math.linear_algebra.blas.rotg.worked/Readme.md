# rotg

[Open the diagram](rotg.frog)

Construct the real Givens rotation for 3 and 4. The radius is 5, cosine is 0.6 and sine is 0.8.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` 3 ``
- `` input-y `` (`` f64 ``) = `` 4 ``

## What to check

- `` r `` (`` f64 ``) = `` 5 ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12
- `` c `` (`` f64 ``) = `` 0.6 ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12
- `` s `` (`` f64 ``) = `` 0.8 ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.blas.rotg.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.blas.rotg ``
