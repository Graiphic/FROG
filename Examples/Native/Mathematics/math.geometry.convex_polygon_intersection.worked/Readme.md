# Convex Polygon Intersection

[Open the diagram](convex_polygon_intersection.frog)

With x1 = [0, 2, 2, 0], y1 = [0, 0, 2, 2], x2 = [1, 3, 3, 1], y2 = [1, 1, 3, 3], Run displays intersection_x = [1, 2, 2, 1], intersection_y = [1, 1, 2, 2], error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x1 `` (`` f64 ``) = `` {"shape":[4],"values":["0","2","2","0"]} ``
- `` input-y1 `` (`` f64 ``) = `` {"shape":[4],"values":["0","0","2","2"]} ``
- `` input-x2 `` (`` f64 ``) = `` {"shape":[4],"values":["1","3","3","1"]} ``
- `` input-y2 `` (`` f64 ``) = `` {"shape":[4],"values":["1","1","3","3"]} ``

## What to check

- `` intersection_x `` (`` array<f64> ``) = `` [1,2,2,1] ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` intersection_y `` (`` array<f64> ``) = `` [1,1,2,2] ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.geometry.convex_polygon_intersection.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.geometry.convex_polygon_intersection ``
