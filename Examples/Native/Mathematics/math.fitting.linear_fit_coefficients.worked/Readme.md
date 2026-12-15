# Linear Fit Coef

[Open the diagram](linear_fit_coefficients.frog)

With x = [0, 1, 2, ...] (6 elements), y = [1, 3, 5, ...] (6 elements), Run displays slope = 2, intercept = 1.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[6],"values":["0","1","2","3","4","5"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[6],"values":["1","3","5","7","9","11"]} ``

## What to check

- `` slope `` (`` f64 ``) = `` 2 ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10
- `` intercept `` (`` f64 ``) = `` 1 ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10

## Reference

- Example `` math.fitting.linear_fit_coefficients.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.fitting.linear_fit_coefficients ``
