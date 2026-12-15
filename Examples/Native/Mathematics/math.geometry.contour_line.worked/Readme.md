# Contour Line

[Open the diagram](contour_line.frog)

Trace the level supplied to the sampled matrix. The matrix of contour vertices and the curve offsets expose the path.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x_axis `` (`` f64 ``) = `` {"shape":[0],"values":[]} ``
- `` input-y_axis `` (`` f64 ``) = `` {"shape":[0],"values":[]} ``
- `` input-z `` (`` f64 ``) = `` {"shape":[2,3],"values":["0","1","2","1","2","3"]} ``
- `` input-level `` (`` f64 ``) = `` 1.5 ``

## What to check

- `` points `` (`` array<f64,rank=2> ``) = `` {"elements":[0.5,1,1,0.5,1.5,0],"shape":[3,2]} ``  
  Absolute tolerance 2e-11, relative tolerance 2e-11
- `` curve_offsets `` (`` array<i32> ``) = `` [0,3] ``  
  Exact match

## Reference

- Example `` math.geometry.contour_line.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.geometry.contour_line ``
