# Goodness of Fit

[Open the diagram](goodness_of_fit.frog)

Compare a fitted line with its exact observations. The residual sum of squares and RMSE are zero and R squared is one.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-y `` (`` f64 ``) = `` {"shape":[4],"values":["2","4","6","8"]} ``
- `` input-best_fit `` (`` f64 ``) = `` {"shape":[4],"values":["2","4","6","8"]} ``
- `` input-weight `` (`` f64 ``) = `` {"shape":[4],"values":["1","1","1","1"]} ``
- `` input-degree_of_freedom `` (`` i32 ``) = `` 2 ``

## What to check

- `` sse `` (`` f64 ``) = `` 0 ``  
  Exact match
- `` r_square `` (`` f64 ``) = `` 1 ``  
  Exact match
- `` rmse `` (`` f64 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.fitting.goodness_of_fit.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.fitting.goodness_of_fit ``
