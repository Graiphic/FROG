# Negative Feedback with Rational Polynomials

[Open the diagram](negative_feedback.frog)

With numerator = [1, 1], denominator = [2, 1], numerator2 = [2], denominator2 = [3, 1], Run displays numerator_out = [3, 4, 1], denominator_out = [8, 7, 1], error = 0.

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
- `` denominator_out `` (`` array<f64> ``) = `` [8,7,1] ``  
  Exact match
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.polynomial.negative_feedback.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.polynomial.negative_feedback ``
