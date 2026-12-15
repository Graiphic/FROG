# Power Fit Coef

[Open the diagram](power_fit_coefficients.frog)

With x = [1, 2, 3, ...] (6 elements), y = [3, 12, 27, ...] (6 elements), tolerance = 1e-10, Run displays amplitude = 3, power = 2.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[6],"values":["1","2","3","4","5","6"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[6],"values":["3","12","27","48","75","108"]} ``
- `` input-tolerance `` (`` f64 ``) = `` 1e-10 ``

## What to check

- `` amplitude `` (`` f64 ``) = `` 3 ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10
- `` power `` (`` f64 ``) = `` 2 ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10

## Reference

- Example `` math.fitting.power_fit_coefficients.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.fitting.power_fit_coefficients ``
