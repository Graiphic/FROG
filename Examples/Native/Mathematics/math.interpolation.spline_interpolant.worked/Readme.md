# Spline Interpolant

[Open the diagram](spline_interpolant.frog)

With x = [0, 1, 2], y = [0, 1, 8], initial_boundary = 0, final_boundary = 12, Run displays interpolant = [0, 6, 12], error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[3],"values":["0","1","2"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[3],"values":["0","1","8"]} ``
- `` input-initial_boundary `` (`` f64 ``) = `` 0 ``
- `` input-final_boundary `` (`` f64 ``) = `` 12 ``

## What to check

- `` interpolant `` (`` array<f64> ``) = `` [0,6,12] ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.interpolation.spline_interpolant.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.interpolation.spline_interpolant ``
