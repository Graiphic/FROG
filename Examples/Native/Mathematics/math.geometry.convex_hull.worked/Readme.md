# Convex Hull

[Open the diagram](convex_hull.frog)

With x = [0, 2, 2, 0, 1], y = [0, 0, 2, 2, 1], Run displays hull = [0, 1, 2, 3, 0], error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[5],"values":["0","2","2","0","1"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[5],"values":["0","0","2","2","1"]} ``

## What to check

- `` hull `` (`` array<i32> ``) = `` [0,1,2,3,0] ``  
  Exact match
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.geometry.convex_hull.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.geometry.convex_hull ``
