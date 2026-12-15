# Linear Fit Intvl

[Open the diagram](linear_fit_intervals.frog)

Compute the confidence intervals for the exact line y=2x+1 using its known slope and intercept. Both bounds reproduce the fitted line.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[6],"values":["1","2","3","4","5","6"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[6],"values":["3","5","7","9","11","13"]} ``
- `` input-slope `` (`` f64 ``) = `` 2 ``
- `` input-intercept `` (`` f64 ``) = `` 1 ``

## What to check

- `` lower_bound `` (`` array<f64> ``) = `` [3,5,7,9,11,13] ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10
- `` upper_bound `` (`` array<f64> ``) = `` [3,5,7,9,11,13] ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10

## Reference

- Example `` math.fitting.linear_fit_intervals.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.fitting.linear_fit_intervals ``
