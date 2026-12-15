# Interpolate 1D Fourier

[Open the diagram](interpolate_1d_fourier.frog)

With x = [3, -2, 7, 1, 9], n = 5, type = 0, dt_in = 0.4, Run displays y = [3, -2, 7, 1, 9], interpolation_size = 5, dt_out = 0.4, error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[5],"values":["3","-2","7","1","9"]} ``
- `` input-n `` (`` i32 ``) = `` 5 ``
- `` input-type `` (`` u16 ``) = `` 0 ``
- `` input-dt_in `` (`` f64 ``) = `` 0.4 ``

## What to check

- `` y `` (`` array<f64> ``) = `` [3,-2,7,1,9] ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` interpolation_size `` (`` i32 ``) = `` 5 ``  
  Exact match
- `` dt_out `` (`` f64 ``) = `` 0.4 ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.interpolation.interpolate_1d_fourier.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.interpolation.interpolate_1d_fourier ``
