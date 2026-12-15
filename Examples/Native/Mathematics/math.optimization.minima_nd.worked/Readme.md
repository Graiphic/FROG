# Locate the minimum of a paraboloid

[Open the diagram](localiser-le-minimum-d-un-paraboloide.frog)

Find the coordinates where both squared terms vanish.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-accuracy `` (`` f64 ``) = `` 1e-06 ``
- `` input-formula `` (`` string ``) = `` "(x-2)^2+(y-1)^2" ``
- `` input-start `` (`` f64 ``) = `` {"shape":[2],"values":["0","0"]} ``
- `` input-end `` (`` f64 ``) = `` {"shape":[2],"values":["4","4"]} ``
- `` input-variables `` (`` string ``) = `` {"shape":[2],"values":["x","y"]} ``

## What to check

- `` minima `` (`` array<f64,rank=2> ``) = `` {"elements":[2,1],"shape":[1,2]} ``  
  Exact match
- `` costs `` (`` array<f64> ``) = `` [0] ``  
  Exact match

## Reference

- Example `` math.optimization.minima_nd.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.optimization.minima_nd ``
