# rot

[Open the diagram](rot.frog)

With x = [1, 2], y = [3, 4], c = 0, s = 1, Run displays x_out = [3, 4], y_out = [-1, -2].

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[2],"values":["1","2"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[2],"values":["3","4"]} ``
- `` input-c `` (`` f64 ``) = `` 0 ``
- `` input-s `` (`` f64 ``) = `` 1 ``

## What to check

- `` x_out `` (`` array<f64> ``) = `` [3,4] ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12
- `` y_out `` (`` array<f64> ``) = `` [-1,-2] ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.blas.rot.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.blas.rot ``
