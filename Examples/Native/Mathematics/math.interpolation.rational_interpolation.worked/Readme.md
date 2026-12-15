# Rational Interpolation

[Open the diagram](rational_interpolation.frog)

With x = [0, 1, 2], y = [1, 2, 5], x_value = 0.5, Run displays interpolation_value = 1.4, interpolation_error = 0.06666666666666667, error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[3],"values":["0","1","2"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[3],"values":["1","2","5"]} ``
- `` input-x_value `` (`` f64 ``) = `` 0.5 ``

## What to check

- `` interpolation_value `` (`` f64 ``) = `` 1.4 ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` interpolation_error `` (`` f64 ``) = `` 0.06666666666666667 ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.interpolation.rational_interpolation.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.interpolation.rational_interpolation ``
