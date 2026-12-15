# Voronoi Diagram

[Open the diagram](voronoi_diagram.frog)

With x = [0, 2, 0], y = [0, 0, 2], Run displays vertices = 1 x 2 array, edges = 3 x 2 array, directions = 3 x 2 array, sites = 3 x 2 array, edge_kind = [1, 1, 1], error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[3],"values":["0","2","0"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[3],"values":["0","0","2"]} ``

## What to check

- `` vertices `` (`` array<f64,rank=2> ``) = `` {"elements":[1.0,1],"shape":[1,2]} ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` edges `` (`` array<i32,rank=2> ``) = `` {"elements":[0,-1,0,-1,0,-1],"shape":[3,2]} ``  
  Exact match
- `` directions `` (`` array<f64,rank=2> ``) = `` {"elements":[-1,0,0,-1,0.7071067811865475,0.7071067811865475],"shape":[3,2]} ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` sites `` (`` array<i32,rank=2> ``) = `` {"elements":[0,2,0,1,2,1],"shape":[3,2]} ``  
  Exact match
- `` edge_kind `` (`` array<i32> ``) = `` [1,1,1] ``  
  Exact match
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.geometry.voronoi_diagram.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.geometry.voronoi_diagram ``
