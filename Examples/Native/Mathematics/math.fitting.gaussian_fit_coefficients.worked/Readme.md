# Gauss Fit Coef

[Open the diagram](gaussian_fit_coefficients.frog)

Fit nine samples of a Gaussian pulse with peak 5 at x=1 and standard deviation 2. Read the recovered center and amplitude.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[9],"values":["-3","-2","-1","0","1","2","3","4","5"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[9],"values":["0.6766764161830635","1.6232623367917487","3.032653298563167","4.412484512922977","5.0","4.412484512922977","3.032653298563167","1.6232623367917487","0.6766764161830635"]} ``
- `` input-tolerance `` (`` f64 ``) = `` 1e-10 ``

## What to check

- `` center `` (`` f64 ``) = `` 1 ``  
  Absolute tolerance 2e-07, relative tolerance 2e-07
- `` amplitude `` (`` f64 ``) = `` 5 ``  
  Absolute tolerance 2e-07, relative tolerance 2e-07

## Reference

- Example `` math.fitting.gaussian_fit_coefficients.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.fitting.gaussian_fit_coefficients ``
