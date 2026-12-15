# nth Derivative

[Open the diagram](derivative.frog)

With p = [1, 2, 3], order = 1, Run displays result = [2, 6], error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-p `` (`` f64 ``) = `` {"shape":[3],"values":["1","2","3"]} ``
- `` input-order `` (`` i32 ``) = `` 1 ``

## What to check

- `` result `` (`` array<f64> ``) = `` [2,6] ``  
  Exact match
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.polynomial.derivative.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.polynomial.derivative ``
