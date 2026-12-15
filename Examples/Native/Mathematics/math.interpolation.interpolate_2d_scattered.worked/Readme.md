# Interpolate 2D Scattered

[Open the diagram](interpolate_2d_scattered.frog)

With x = [0, 1, 0], y = [0, 0, 1], z = [1, 3, 4], xi = 1 x 2 array, yi = 1 x 2 array, method = 0, Run displays zi = 1 x 2 array.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[3],"values":["0","1","0"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[3],"values":["0","0","1"]} ``
- `` input-z `` (`` f64 ``) = `` {"shape":[3],"values":["1","3","4"]} ``
- `` input-xi `` (`` f64 ``) = `` {"shape":[1,2],"values":["0.25","0"]} ``
- `` input-yi `` (`` f64 ``) = `` {"shape":[1,2],"values":["0.25","0"]} ``
- `` input-method `` (`` i32 ``) = `` 0 ``

## What to check

- `` zi `` (`` array<f64,rank=2> ``) = `` {"elements":[1,1],"shape":[1,2]} ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10

## Reference

- Example `` math.interpolation.interpolate_2d_scattered.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.interpolation.interpolate_2d_scattered ``
