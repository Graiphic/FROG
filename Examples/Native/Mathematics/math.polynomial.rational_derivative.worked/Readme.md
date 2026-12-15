# nth Derivative of Rational Polynomial

[Open the diagram](rational_derivative.frog)

With numerator = [1], denominator = [1, 1], Run displays numerator_out = [-1], denominator_out = [1, 2, 1], error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-numerator `` (`` f64 ``) = `` {"shape":[1],"values":["1"]} ``
- `` input-denominator `` (`` f64 ``) = `` {"shape":[2],"values":["1","1"]} ``

## What to check

- `` numerator_out `` (`` array<f64> ``) = `` [-1] ``  
  Exact match
- `` denominator_out `` (`` array<f64> ``) = `` [1,2,1] ``  
  Exact match
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.polynomial.rational_derivative.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.polynomial.rational_derivative ``
