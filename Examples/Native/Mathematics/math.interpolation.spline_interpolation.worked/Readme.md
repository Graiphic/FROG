# Spline Interpolation

[Open the diagram](spline_interpolation.frog)

With x = [0, 1, 2], y = [0, 1, 0], interpolant = [0, 0, 0], x_value = 0.5, Run displays interpolation_value = 0.5, error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[3],"values":["0","1","2"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[3],"values":["0","1","0"]} ``
- `` input-interpolant `` (`` f64 ``) = `` {"shape":[3],"values":["0","0","0"]} ``
- `` input-x_value `` (`` f64 ``) = `` 0.5 ``

## What to check

- `` interpolation_value `` (`` f64 ``) = `` 0.5 ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.interpolation.spline_interpolation.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.interpolation.spline_interpolation ``
