# Normalize with Highest Den Term

[Open the diagram](normalize_high.frog)

With numerator = [2, 4], denominator = [4, 6, 2], Run displays numerator_out = [1, 2], denominator_out = [2, 3, 1], error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-numerator `` (`` f64 ``) = `` {"shape":[2],"values":["2","4"]} ``
- `` input-denominator `` (`` f64 ``) = `` {"shape":[3],"values":["4","6","2"]} ``

## What to check

- `` numerator_out `` (`` array<f64> ``) = `` [1,2] ``  
  Exact match
- `` denominator_out `` (`` array<f64> ``) = `` [2,3,1] ``  
  Exact match
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.polynomial.normalize_high.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.polynomial.normalize_high ``
