# Delaunay Triangulation

[Open the diagram](delaunay_triangulation.frog)

With x = [0, 2, 0], y = [0, 0, 2], Run displays triangles = 1 x 3 array, error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[3],"values":["0","2","0"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[3],"values":["0","0","2"]} ``

## What to check

- `` triangles `` (`` array<i32,rank=2> ``) = `` {"elements":[0,1,2],"shape":[1,3]} ``  
  Exact match
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.geometry.delaunay_triangulation.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.geometry.delaunay_triangulation ``
