# Polygon Centroid

[Open the diagram](polygon_centroid.frog)

With x = [0, 6, 0], y = [0, 0, 3], Run displays centroid_x = 2, centroid_y = 1, error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[3],"values":["0","6","0"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[3],"values":["0","0","3"]} ``

## What to check

- `` centroid_x `` (`` f64 ``) = `` 2 ``  
  Exact match
- `` centroid_y `` (`` f64 ``) = `` 1 ``  
  Exact match
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.geometry.polygon_centroid.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.geometry.polygon_centroid ``
