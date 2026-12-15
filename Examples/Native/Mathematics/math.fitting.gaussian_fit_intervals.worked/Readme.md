# Gauss Fit Intvl

[Open the diagram](gaussian_fit_intervals.frog)

Inspect the confidence bounds when the sample follows the supplied gaussian model exactly. The zero residual makes both bounds coincide with its fitted values.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[9],"values":["-3","-2","-1","0","1","2","3","4","5"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[9],"values":["0.6766764161830635","1.6232623367917487","3.032653298563167","4.412484512922977","5.0","4.412484512922977","3.032653298563167","1.6232623367917487","0.6766764161830635"]} ``
- `` input-amplitude `` (`` f64 ``) = `` 5 ``
- `` input-center `` (`` f64 ``) = `` 1 ``
- `` input-standard_deviation `` (`` f64 ``) = `` 2 ``

## What to check

- `` lower_bound `` (`` array<f64> ``) = `` [0.6766764161830635,1.6232623367917487,3.032653298563167,4.412484512922977,5.0,4.412484512922977,3.032653298563167,1.6232623367917487,0.6766764161830635] ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10
- `` upper_bound `` (`` array<f64> ``) = `` [0.6766764161830635,1.6232623367917487,3.032653298563167,4.412484512922977,5.0,4.412484512922977,3.032653298563167,1.6232623367917487,0.6766764161830635] ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10

## Reference

- Example `` math.fitting.gaussian_fit_intervals.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.fitting.gaussian_fit_intervals ``
