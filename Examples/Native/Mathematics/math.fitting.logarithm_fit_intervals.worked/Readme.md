# Log Fit Intvl

[Open the diagram](logarithm_fit_intervals.frog)

Inspect the confidence bounds when the sample follows the supplied logarithm model exactly. The zero residual makes both bounds coincide with its fitted values.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[6],"values":["1","2","3","4","5","6"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[6],"values":["0.9542425094393249","1.5563025007672873","1.9084850188786497","2.1583624920952498","2.3521825181113627","2.510545010206612"]} ``
- `` input-amplitude `` (`` f64 ``) = `` 2 ``
- `` input-scale `` (`` f64 ``) = `` 3 ``
- `` input-base `` (`` f64 ``) = `` 10 ``

## What to check

- `` lower_bound `` (`` array<f64> ``) = `` [0.9542425094393249,1.5563025007672873,1.9084850188786497,2.1583624920952498,2.3521825181113627,2.510545010206612] ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10
- `` upper_bound `` (`` array<f64> ``) = `` [0.9542425094393249,1.5563025007672873,1.9084850188786497,2.1583624920952498,2.3521825181113627,2.510545010206612] ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10

## Reference

- Example `` math.fitting.logarithm_fit_intervals.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.fitting.logarithm_fit_intervals ``
