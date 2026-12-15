# Lin. Evaluation

[Open the diagram](linear_evaluate.frog)

With x = [-1, 0, 4], a = 2, b = -3, Run displays result = [-5, -3, 5], error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[3],"values":["-1","0","4"]} ``
- `` input-a `` (`` f64 ``) = `` 2 ``
- `` input-b `` (`` f64 ``) = `` -3 ``

## What to check

- `` result `` (`` array<f64> ``) = `` [-5,-3,5] ``  
  Exact match
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.polynomial.linear_evaluate.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.polynomial.linear_evaluate ``
