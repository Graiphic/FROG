# 3D Coordinate Conversion

[Open the diagram](coordinate_conversion_3d.frog)

With conversion_type = 0, axis1 = 2.0, axis2 = 2.0, axis3 = 3.0, Run displays axis1_out = 4.123105625617661, axis2_out = 0.7853981633974483, axis3_out = 0.7559694104239078, error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-conversion_type `` (`` u16 ``) = `` 0 ``
- `` input-axis1 `` (`` f64 ``) = `` 2.0 ``
- `` input-axis2 `` (`` f64 ``) = `` 2.0 ``
- `` input-axis3 `` (`` f64 ``) = `` 3.0 ``

## What to check

- `` axis1_out `` (`` f64 ``) = `` 4.123105625617661 ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` axis2_out `` (`` f64 ``) = `` 0.7853981633974483 ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` axis3_out `` (`` f64 ``) = `` 0.7559694104239078 ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.geometry.coordinate_conversion_3d.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.geometry.coordinate_conversion_3d ``
