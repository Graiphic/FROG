# Divide Rational Polynomials

[Open the diagram](rational_divide.frog)

With numerator = [1, 1], denominator = [2, 1], numerator2 = [2], denominator2 = [3, 1], Run displays numerator_out = [3, 4, 1], denominator_out = [4, 2], error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-numerator `` (`` f64 ``) = `` {"shape":[2],"values":["1","1"]} ``
- `` input-denominator `` (`` f64 ``) = `` {"shape":[2],"values":["2","1"]} ``
- `` input-numerator2 `` (`` f64 ``) = `` {"shape":[1],"values":["2"]} ``
- `` input-denominator2 `` (`` f64 ``) = `` {"shape":[2],"values":["3","1"]} ``

## What to check

- `` numerator_out `` (`` array<f64> ``) = `` [3,4,1] ``  
  Exact match
- `` denominator_out `` (`` array<f64> ``) = `` [4,2] ``  
  Exact match
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.polynomial.rational_divide.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.polynomial.rational_divide ``
