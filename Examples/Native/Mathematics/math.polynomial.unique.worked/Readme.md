# Unique Numbers and Multiplicity

[Open the diagram](unique.frog)

With numbers = [1, 1, 2, 3, 3], Run displays result = [1, 2, 3], multiplicity = [2, 1, 2], error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-numbers `` (`` f64 ``) = `` {"shape":[5],"values":["1","1","2","3","3"]} ``

## What to check

- `` result `` (`` array<f64> ``) = `` [1,2,3] ``  
  Exact match
- `` multiplicity `` (`` array<i32> ``) = `` [2,1,2] ``  
  Exact match
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.polynomial.unique.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.polynomial.unique ``
