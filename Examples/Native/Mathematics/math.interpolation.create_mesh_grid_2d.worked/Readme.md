# Create Mesh Grid (2D)

[Open the diagram](create_mesh_grid_2d.frog)

With x_domain = [10, 20, 30], y_domain = [1, 2], Run displays x = 2 x 3 array, y = 2 x 3 array, error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x_domain `` (`` f64 ``) = `` {"shape":[3],"values":["10","20","30"]} ``
- `` input-y_domain `` (`` f64 ``) = `` {"shape":[2],"values":["1","2"]} ``

## What to check

- `` x `` (`` array<f64,rank=2> ``) = `` {"elements":[10,20,30,10,20,30],"shape":[2,3]} ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` y `` (`` array<f64,rank=2> ``) = `` {"elements":[1,1,1,2,2,2],"shape":[2,3]} ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.interpolation.create_mesh_grid_2d.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.interpolation.create_mesh_grid_2d ``
