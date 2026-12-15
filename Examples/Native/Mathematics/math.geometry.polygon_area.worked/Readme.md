# Polygon Area

[Open the diagram](polygon_area.frog)

With x = [0, 4, 0], y = [0, 0, 3], Run displays signed_area = 6, error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[3],"values":["0","4","0"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[3],"values":["0","0","3"]} ``

## What to check

- `` signed_area `` (`` f64 ``) = `` 6 ``  
  Exact match
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.geometry.polygon_area.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.geometry.polygon_area ``
