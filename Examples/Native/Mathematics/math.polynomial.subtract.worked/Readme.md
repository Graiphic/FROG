# Subtract Poly

[Open the diagram](subtract.frog)

With p = [4, 6], q = [1, 2], Run displays result = [3, 4], error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-p `` (`` f64 ``) = `` {"shape":[2],"values":["4","6"]} ``
- `` input-q `` (`` f64 ``) = `` {"shape":[2],"values":["1","2"]} ``

## What to check

- `` result `` (`` array<f64> ``) = `` [3,4] ``  
  Exact match
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.polynomial.subtract.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.polynomial.subtract ``
