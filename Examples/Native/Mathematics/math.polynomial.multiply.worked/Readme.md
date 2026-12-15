# Multiply Poly

[Open the diagram](multiply.frog)

With p = [1, 2], q = [3, 4], Run displays result = [3, 10, 8], error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-p `` (`` f64 ``) = `` {"shape":[2],"values":["1","2"]} ``
- `` input-q `` (`` f64 ``) = `` {"shape":[2],"values":["3","4"]} ``

## What to check

- `` result `` (`` array<f64> ``) = `` [3,10,8] ``  
  Exact match
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.polynomial.multiply.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.polynomial.multiply ``
