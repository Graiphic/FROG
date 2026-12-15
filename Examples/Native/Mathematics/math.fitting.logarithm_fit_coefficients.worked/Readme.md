# Log Fit Coef

[Open the diagram](logarithm_fit_coefficients.frog)

Recover amplitude 2 and scale 3 from six samples of 2 log10(3x).

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[6],"values":["1","2","3","4","5","6"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[6],"values":["0.9542425094393249","1.5563025007672873","1.9084850188786497","2.1583624920952498","2.3521825181113627","2.510545010206612"]} ``
- `` input-base `` (`` f64 ``) = `` 10 ``
- `` input-tolerance `` (`` f64 ``) = `` 1e-10 ``

## What to check

- `` amplitude `` (`` f64 ``) = `` 2 ``  
  Absolute tolerance 2e-08, relative tolerance 2e-08
- `` scale `` (`` f64 ``) = `` 3 ``  
  Absolute tolerance 2e-08, relative tolerance 2e-08

## Reference

- Example `` math.fitting.logarithm_fit_coefficients.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.fitting.logarithm_fit_coefficients ``
