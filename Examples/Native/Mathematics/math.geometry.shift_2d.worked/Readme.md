# 2D Shift

[Open the diagram](shift_2d.frog)

With dx = 2.0, dy = -3.0, x = 1.0, y = 2.0, Run displays x_out = 3.0, y_out = -1.0, error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-dx `` (`` f64 ``) = `` 2.0 ``
- `` input-dy `` (`` f64 ``) = `` -3.0 ``
- `` input-x `` (`` f64 ``) = `` 1.0 ``
- `` input-y `` (`` f64 ``) = `` 2.0 ``

## What to check

- `` x_out `` (`` f64 ``) = `` 3.0 ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` y_out `` (`` f64 ``) = `` -1.0 ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.geometry.shift_2d.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.geometry.shift_2d ``
