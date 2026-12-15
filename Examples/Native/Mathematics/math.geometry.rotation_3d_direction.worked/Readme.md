# 3D Rot. (Direct)

[Open the diagram](rotation_3d_direction.frog)

With x = 1.0, y = 2.0, z = 3.0, direction_cosines = 3 x 3 array, Run displays x_out = 2.0, y_out = -1.0, z_out = 3.0, error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` 1.0 ``
- `` input-y `` (`` f64 ``) = `` 2.0 ``
- `` input-z `` (`` f64 ``) = `` 3.0 ``
- `` input-direction_cosines `` (`` f64 ``) = `` {"shape":[3,3],"values":["0","1","0","-1","0","0","0","0","1"]} ``

## What to check

- `` x_out `` (`` f64 ``) = `` 2.0 ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` y_out `` (`` f64 ``) = `` -1.0 ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` z_out `` (`` f64 ``) = `` 3.0 ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.geometry.rotation_3d_direction.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.geometry.rotation_3d_direction ``
