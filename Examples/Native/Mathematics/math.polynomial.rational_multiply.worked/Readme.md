# Multiply Rational Polynomials

[Open the diagram](rational_multiply.frog)

With numerator = [1, 1], denominator = [2, 1], numerator2 = [2], denominator2 = [3, 1], Run displays numerator_out = [2, 2], denominator_out = [6, 5, 1], error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-numerator `` (`` f64 ``) = `` {"shape":[2],"values":["1","1"]} ``
- `` input-denominator `` (`` f64 ``) = `` {"shape":[2],"values":["2","1"]} ``
- `` input-numerator2 `` (`` f64 ``) = `` {"shape":[1],"values":["2"]} ``
- `` input-denominator2 `` (`` f64 ``) = `` {"shape":[2],"values":["3","1"]} ``

## What to check

- `` numerator_out `` (`` array<f64> ``) = `` [2,2] ``  
  Exact match
- `` denominator_out `` (`` array<f64> ``) = `` [6,5,1] ``  
  Exact match
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.polynomial.rational_multiply.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.polynomial.rational_multiply ``
