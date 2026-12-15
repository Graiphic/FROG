# Point in Polygon

[Open the diagram](point_in_polygon.frog)

With x = [0, 4, 0], y = [0, 0, 3], x_query = 1, y_query = 1, Run displays inside = true, boundary = false, error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[3],"values":["0","4","0"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[3],"values":["0","0","3"]} ``
- `` input-x_query `` (`` f64 ``) = `` 1 ``
- `` input-y_query `` (`` f64 ``) = `` 1 ``

## What to check

- `` inside `` (`` bool ``) = `` true ``  
  Exact match
- `` boundary `` (`` bool ``) = `` false ``  
  Exact match
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.geometry.point_in_polygon.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.geometry.point_in_polygon ``
