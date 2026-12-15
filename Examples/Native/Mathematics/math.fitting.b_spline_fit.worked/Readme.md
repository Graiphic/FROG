# B-Spline Fit

[Open the diagram](b_spline_fit.frog)

Fit the line y = 1 + 2x with four spline control points. The sampled fitted ordinates reproduce the line.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[6],"values":["1","2","3","4","5","6"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[6],"values":["3","5","7","9","11","13"]} ``
- `` input-control_points `` (`` i32 ``) = `` 4 ``
- `` input-parameter_selection `` (`` u16 ``) = `` 0 ``

## What to check

- `` best_fit_y `` (`` array<f64> ``) = `` [3,5,7,9,11,13] ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10

## Reference

- Example `` math.fitting.b_spline_fit.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.fitting.b_spline_fit ``
