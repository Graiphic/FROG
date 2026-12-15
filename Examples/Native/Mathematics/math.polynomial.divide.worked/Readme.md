# Divide Poly

[Open the diagram](divide.frog)

With p = [3, 10, 8], q = [1, 2], Run displays quotient = [3, 4], remainder = [0], error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-p `` (`` f64 ``) = `` {"shape":[3],"values":["3","10","8"]} ``
- `` input-q `` (`` f64 ``) = `` {"shape":[2],"values":["1","2"]} ``

## What to check

- `` quotient `` (`` array<f64> ``) = `` [3,4] ``  
  Exact match
- `` remainder `` (`` array<f64> ``) = `` [0] ``  
  Exact match
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.polynomial.divide.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.polynomial.divide ``
