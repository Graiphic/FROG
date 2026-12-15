# Hermite Interpolation 1D

[Open the diagram](hermite_interpolation_1d.frog)

Sample the straight line y = 2x at 0.5 and 1.5. The interpolated ordinates are 1 and 3.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[4],"values":["0","1","2","3"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[4],"values":["0","2","4","6"]} ``
- `` input-xi `` (`` f64 ``) = `` {"shape":[2],"values":["0.5","1.5"]} ``

## What to check

- `` yi `` (`` array<f64> ``) = `` [1,3] ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.interpolation.hermite_interpolation_1d.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.interpolation.hermite_interpolation_1d ``
