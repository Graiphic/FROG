# drotmg

[Open the diagram](drotmg.frog)

Construct the modified Givens rotation of 3 and 4 with both scale factors equal to 1. The leading component is 6.25 and the flag is 1.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` 3 ``
- `` input-y `` (`` f64 ``) = `` 4 ``
- `` input-d1_in `` (`` f64 ``) = `` 1 ``
- `` input-d2_in `` (`` f64 ``) = `` 1 ``

## What to check

- `` r `` (`` f64 ``) = `` 6.25 ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12
- `` rotation_matrix_flag `` (`` i32 ``) = `` 1 ``  
  Exact match

## Reference

- Example `` math.linear_algebra.blas.drotmg.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.blas.drotmg ``
