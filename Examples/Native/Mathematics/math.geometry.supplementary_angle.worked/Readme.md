# Supplementary Angle

[Open the diagram](supplementary_angle.frog)

With angle_units = 2, angle_range = 1, angle = 30, Run displays angle_out = 150, error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-angle_units `` (`` i32 ``) = `` 2 ``
- `` input-angle_range `` (`` u16 ``) = `` 1 ``
- `` input-angle `` (`` f64 ``) = `` 30 ``

## What to check

- `` angle_out `` (`` f64 ``) = `` 150 ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.geometry.supplementary_angle.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.geometry.supplementary_angle ``
