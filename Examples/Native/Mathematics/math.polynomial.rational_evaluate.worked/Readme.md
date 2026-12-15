# 1D Rational Polynomial Evaluation

[Open the diagram](rational_evaluate.frog)

With numerator = [1], denominator = [1, 1], x = [-1], Run displays error = -9602.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-numerator `` (`` f64 ``) = `` {"shape":[1],"values":["1"]} ``
- `` input-denominator `` (`` f64 ``) = `` {"shape":[2],"values":["1","1"]} ``
- `` input-x `` (`` f64 ``) = `` {"shape":[1],"values":["-1"]} ``

## What to check

- `` error `` (`` i32 ``) = `` -9602 ``  
  Exact match

## Reference

- Example `` math.polynomial.rational_evaluate.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.polynomial.rational_evaluate ``
