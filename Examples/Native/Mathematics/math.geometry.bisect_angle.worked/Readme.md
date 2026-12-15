# Bisect Angle

[Open the diagram](bisect_angle.frog)

With angle_units = 2, angle_range = 1, shortest_arc = false, start = 10, end = 350, Run displays angle_out = 180.0, error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-angle_units `` (`` i32 ``) = `` 2 ``
- `` input-angle_range `` (`` u16 ``) = `` 1 ``
- `` input-shortest_arc `` (`` bool ``) = `` false ``
- `` input-start `` (`` f64 ``) = `` 10 ``
- `` input-end `` (`` f64 ``) = `` 350 ``

## What to check

- `` angle_out `` (`` f64 ``) = `` 180.0 ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.geometry.bisect_angle.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.geometry.bisect_angle ``
