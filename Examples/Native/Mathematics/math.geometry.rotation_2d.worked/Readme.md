# 2D Rotation

[Open the diagram](rotation_2d.frog)

With theta = 1.5707963267948966, x = 1.0, y = 2.0, Run displays x_out = 2.0, y_out = -1.0, error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-theta `` (`` f64 ``) = `` 1.5707963267948966 ``
- `` input-x `` (`` f64 ``) = `` 1.0 ``
- `` input-y `` (`` f64 ``) = `` 2.0 ``

## What to check

- `` x_out `` (`` f64 ``) = `` 2.0 ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` y_out `` (`` f64 ``) = `` -1.0 ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.geometry.rotation_2d.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.geometry.rotation_2d ``
