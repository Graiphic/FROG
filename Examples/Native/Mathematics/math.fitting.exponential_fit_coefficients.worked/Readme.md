# Exp Fit Coef

[Open the diagram](exponential_fit_coefficients.frog)

With x = [0, 1, 2, ...] (6 elements), y = [2.0, 1.2130613194252668, 0.7357588823428847, ...] (6 elements), tolerance = 1e-10, Run displays amplitude = 2, damping = -0.5.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[6],"values":["0","1","2","3","4","5"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[6],"values":["2.0","1.2130613194252668","0.7357588823428847","0.44626032029685964","0.2706705664732254","0.1641699972477976"]} ``
- `` input-tolerance `` (`` f64 ``) = `` 1e-10 ``

## What to check

- `` amplitude `` (`` f64 ``) = `` 2 ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10
- `` damping `` (`` f64 ``) = `` -0.5 ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10

## Reference

- Example `` math.fitting.exponential_fit_coefficients.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.fitting.exponential_fit_coefficients ``
