# Cholesky Update

[Open the diagram](cholesky_update.frog)

With r = 2 x 2 array, x = [0, 0], Run displays result = 2 x 2 array.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-r `` (`` f64 ``) = `` {"shape":[2,2],"values":["1","0","0","1"]} ``
- `` input-x `` (`` f64 ``) = `` {"shape":[2],"values":["0","0"]} ``

## What to check

- `` result `` (`` array<f64,rank=2> ``) = `` {"elements":[1,0,0,1],"shape":[2,2]} ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.cholesky_update.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.cholesky_update ``
