# Add Poly

[Open the diagram](add.frog)

With p = [1, 2], q = [3, 4], Run displays result = [4, 6], error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-p `` (`` f64 ``) = `` {"shape":[2],"values":["1","2"]} ``
- `` input-q `` (`` f64 ``) = `` {"shape":[2],"values":["3","4"]} ``

## What to check

- `` result `` (`` array<f64> ``) = `` [4,6] ``  
  Exact match
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.polynomial.add.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.polynomial.add ``
