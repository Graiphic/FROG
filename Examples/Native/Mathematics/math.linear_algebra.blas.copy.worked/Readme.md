# copy

[Open the diagram](copy.frog)

With x = [2, 3], y = [0, 0], Run displays result = [2, 3].

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[2],"values":["2","3"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[2],"values":["0","0"]} ``

## What to check

- `` result `` (`` array<f64> ``) = `` [2,3] ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.blas.copy.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.blas.copy ``
