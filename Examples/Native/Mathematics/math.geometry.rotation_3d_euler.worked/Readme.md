# 3D Rot. (Euler)

[Open the diagram](rotation_3d_euler.frog)

A zero Euler rotation preserves the vector (1, 2, 3).

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` 1 ``
- `` input-y `` (`` f64 ``) = `` 2 ``
- `` input-z `` (`` f64 ``) = `` 3 ``
- `` input-rotation_order `` (`` u16 ``) = `` 0 ``

## What to check

- `` x_out `` (`` f64 ``) = `` 1 ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12
- `` y_out `` (`` f64 ``) = `` 2 ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12
- `` z_out `` (`` f64 ``) = `` 3 ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.geometry.rotation_3d_euler.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.geometry.rotation_3d_euler ``
