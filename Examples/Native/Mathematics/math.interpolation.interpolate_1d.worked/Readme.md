# Interpolate 1D

[Open the diagram](interpolate_1d.frog)

With x = [0, 2, 4], y = [1, 5, 9], method = 1, ntimes = 1, Run displays yi = [1, 3, 5, 7, 9], xi_used = [0, 1, 2, 3, 4], error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[3],"values":["0","2","4"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[3],"values":["1","5","9"]} ``
- `` input-method `` (`` i32 ``) = `` 1 ``
- `` input-ntimes `` (`` i32 ``) = `` 1 ``

## What to check

- `` yi `` (`` array<f64> ``) = `` [1,3,5,7,9] ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` xi_used `` (`` array<f64> ``) = `` [0,1,2,3,4] ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.interpolation.interpolate_1d.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.interpolation.interpolate_1d ``
