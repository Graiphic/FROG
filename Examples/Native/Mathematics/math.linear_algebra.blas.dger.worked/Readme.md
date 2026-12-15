# dger

[Open the diagram](dger.frog)

With x = [1, 2], y = [3, 4], a = 2 x 2 array, alpha = 1, Run displays result = 2 x 2 array.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[2],"values":["1","2"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[2],"values":["3","4"]} ``
- `` input-a `` (`` f64 ``) = `` {"shape":[2,2],"values":["0","0","0","0"]} ``
- `` input-alpha `` (`` f64 ``) = `` 1 ``

## What to check

- `` result `` (`` array<f64,rank=2> ``) = `` {"elements":[3,4,6,8],"shape":[2,2]} ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.blas.dger.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.blas.dger ``
