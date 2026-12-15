# Remove Zeros

[Open the diagram](remove_zeros.frog)

With p = [0, 2, 0, 0], Run displays result = [0, 2], removed = 2, error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-p `` (`` f64 ``) = `` {"shape":[4],"values":["0","2","0","0"]} ``

## What to check

- `` result `` (`` array<f64> ``) = `` [0,2] ``  
  Exact match
- `` removed `` (`` i32 ``) = `` 2 ``  
  Exact match
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.polynomial.remove_zeros.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.polynomial.remove_zeros ``
