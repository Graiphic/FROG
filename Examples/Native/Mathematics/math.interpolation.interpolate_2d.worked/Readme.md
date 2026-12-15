# Interpolate 2D

[Open the diagram](interpolate_2d.frog)

With x = [0, 2], y = [0, 4], z = 2 x 2 array, method = 1, ntimes = 1, Run displays zi = 3 x 3 array, xi_used = 3 x 3 array, yi_used = 3 x 3 array, error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[2],"values":["0","2"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[2],"values":["0","4"]} ``
- `` input-z `` (`` f64 ``) = `` {"shape":[2,2],"values":["1","5","41","45"]} ``
- `` input-method `` (`` i32 ``) = `` 1 ``
- `` input-ntimes `` (`` i32 ``) = `` 1 ``

## What to check

- `` zi `` (`` array<f64,rank=2> ``) = `` {"elements":[1,3,5,21,23,25,41,43,45],"shape":[3,3]} ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` xi_used `` (`` array<f64,rank=2> ``) = `` {"elements":[0,1,2,0,1,2,0,1,2],"shape":[3,3]} ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` yi_used `` (`` array<f64,rank=2> ``) = `` {"elements":[0,0,0,2,2,2,4,4,4],"shape":[3,3]} ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.interpolation.interpolate_2d.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.interpolation.interpolate_2d ``
