# Discrete CDF

[Open the diagram](discrete_cdf.frog)

With p = 0.3, x = 1, Run displays error = 0, cdf = 1.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-p `` (`` f64 ``) = `` 0.3 ``
- `` input-x `` (`` f64 ``) = `` 1 ``

## What to check

- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match
- `` cdf `` (`` f64 ``) = `` 1 ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10

## Reference

- Example `` math.statistics.probability.discrete_cdf.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.statistics.probability.discrete_cdf ``
