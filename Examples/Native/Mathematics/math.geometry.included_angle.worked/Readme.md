# Check for Included Angle

[Open the diagram](included_angle.frog)

With angle_units = 2, angle_range = 1, coerce_angle = false, angle = 5, start = 350, end = 10, Run displays angle_out = 5, included = true, error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-angle_units `` (`` i32 ``) = `` 2 ``
- `` input-angle_range `` (`` u16 ``) = `` 1 ``
- `` input-coerce_angle `` (`` bool ``) = `` false ``
- `` input-angle `` (`` f64 ``) = `` 5 ``
- `` input-start `` (`` f64 ``) = `` 350 ``
- `` input-end `` (`` f64 ``) = `` 10 ``

## What to check

- `` angle_out `` (`` f64 ``) = `` 5 ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` included `` (`` bool ``) = `` true ``  
  Exact match
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.geometry.included_angle.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.geometry.included_angle ``
