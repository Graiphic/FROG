# Covariance Matrix

[Open the diagram](covariance_matrix.frog)

Treat the rows [1,2], [2,4], [3,6] as paired observations. Their sample covariance matrix contains 1, 2, 2 and 4.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[3,2],"values":["1","2","2","4","3","6"]} ``

## What to check

- `` covariance `` (`` array<f64,rank=2> ``) = `` {"elements":[1,2,2,4],"shape":[2,2]} ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12
- `` means `` (`` array<f64> ``) = `` [2,4] ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.statistics.covariance_matrix.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.statistics.covariance_matrix ``
