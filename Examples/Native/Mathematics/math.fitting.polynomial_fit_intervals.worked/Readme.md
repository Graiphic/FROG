# Poly Fit Intvl

[Open the diagram](polynomial_fit_intervals.frog)

Inspect the confidence bounds when the sample follows the supplied polynomial model exactly. The zero residual makes both bounds coincide with its fitted values.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[6],"values":["1","2","3","4","5","6"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[6],"values":["6","17","34","57","86","121"]} ``
- `` input-coefficients `` (`` f64 ``) = `` {"shape":[3],"values":["1","2","3"]} ``

## What to check

- `` lower_bound `` (`` array<f64> ``) = `` [6,17,34,57,86,121] ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10
- `` upper_bound `` (`` array<f64> ``) = `` [6,17,34,57,86,121] ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10

## Reference

- Example `` math.fitting.polynomial_fit_intervals.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.fitting.polynomial_fit_intervals ``
