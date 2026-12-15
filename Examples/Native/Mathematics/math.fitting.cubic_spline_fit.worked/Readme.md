# Cubic Spline Fit

[Open the diagram](cubic_spline_fit.frog)

With x = [0, 1, 2, ...] (6 elements), y = [1, 3, 5, ...] (6 elements), balance_parameter = 0.4, Run displays best_fit = [1, 3, 5, ...] (6 elements).

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[6],"values":["0","1","2","3","4","5"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[6],"values":["1","3","5","7","9","11"]} ``
- `` input-balance_parameter `` (`` f64 ``) = `` 0.4 ``

## What to check

- `` best_fit `` (`` array<f64> ``) = `` [1,3,5,7,9,11] ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10

## Reference

- Example `` math.fitting.cubic_spline_fit.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.fitting.cubic_spline_fit ``
