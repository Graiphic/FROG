# Continuous CDF

[Open the diagram](continuous_cdf.frog)

With a = 2, b = 3, x = 0.5, Run displays error = 0, cdf = 0.6875.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` f64 ``) = `` 2 ``
- `` input-b `` (`` f64 ``) = `` 3 ``
- `` input-x `` (`` f64 ``) = `` 0.5 ``

## What to check

- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match
- `` cdf `` (`` f64 ``) = `` 0.6875 ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10

## Reference

- Example `` math.statistics.probability.continuous_cdf.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.statistics.probability.continuous_cdf ``
