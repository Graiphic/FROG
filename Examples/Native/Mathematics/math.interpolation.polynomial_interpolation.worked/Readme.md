# Polynomial Interpolation

[Open the diagram](polynomial_interpolation.frog)

With x = [0, 1, 2], y = [0, 1, 4], x_value = 1, Run displays interpolation_value = 1, interpolation_error = 0, error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[3],"values":["0","1","2"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[3],"values":["0","1","4"]} ``
- `` input-x_value `` (`` f64 ``) = `` 1 ``

## What to check

- `` interpolation_value `` (`` f64 ``) = `` 1 ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` interpolation_error `` (`` f64 ``) = `` 0 ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.interpolation.polynomial_interpolation.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.interpolation.polynomial_interpolation ``
