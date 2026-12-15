# trsv

[Open the diagram](trsv.frog)

With a = 2 x 2 array, x = [4, 9], Run displays result = [2, 3].

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` f64 ``) = `` {"shape":[2,2],"values":["2","0","0","3"]} ``
- `` input-x `` (`` f64 ``) = `` {"shape":[2],"values":["4","9"]} ``

## What to check

- `` result `` (`` array<f64> ``) = `` [2,3] ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.blas.trsv.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.blas.trsv ``
