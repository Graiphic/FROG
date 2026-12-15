# LU

[Open the diagram](lu.frog)

With a = 2 x 2 array, Run displays l = 2 x 2 array, u = 2 x 2 array.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` f64 ``) = `` {"shape":[2,2],"values":["2","0","0","3"]} ``

## What to check

- `` l `` (`` array<f64,rank=2> ``) = `` {"elements":[1,0,0,1],"shape":[2,2]} ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12
- `` u `` (`` array<f64,rank=2> ``) = `` {"elements":[2,0,0,3],"shape":[2,2]} ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.lu.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.lu ``
