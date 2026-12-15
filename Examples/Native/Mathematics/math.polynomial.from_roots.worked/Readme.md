# Create Poly

[Open the diagram](from_roots.frog)

With roots = [1, 1, -2], Run displays result = [2, -3, 0, 1], error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-roots `` (`` f64 ``) = `` {"shape":[3],"values":["1","1","-2"]} ``

## What to check

- `` result `` (`` array<f64> ``) = `` [2,-3,0,1] ``  
  Exact match
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.polynomial.from_roots.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.polynomial.from_roots ``
