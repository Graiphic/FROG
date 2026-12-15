# Exp Fit Intvl

[Open the diagram](exponential_fit_intervals.frog)

Inspect the confidence bounds when the sample follows the supplied exponential model exactly. The zero residual makes both bounds coincide with its fitted values.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[6],"values":["1","2","3","4","5","6"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[6],"values":["1.2130613194252668","0.7357588823428847","0.44626032029685964","0.2706705664732254","0.1641699972477976","0.09957413673572789"]} ``
- `` input-amplitude `` (`` f64 ``) = `` 2 ``
- `` input-damping `` (`` f64 ``) = `` -0.5 ``

## What to check

- `` lower_bound `` (`` array<f64> ``) = `` [1.2130613194252668,0.7357588823428847,0.44626032029685964,0.2706705664732254,0.1641699972477976,0.09957413673572789] ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10
- `` upper_bound `` (`` array<f64> ``) = `` [1.2130613194252668,0.7357588823428847,0.44626032029685964,0.2706705664732254,0.1641699972477976,0.09957413673572789] ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10

## Reference

- Example `` math.fitting.exponential_fit_intervals.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.fitting.exponential_fit_intervals ``
