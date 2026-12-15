# Continuous Moments

[Open the diagram](continuous_moments.frog)

With a = 2, b = 3, Run displays error = 0, mean = 0.4, variance = 0.04.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` f64 ``) = `` 2 ``
- `` input-b `` (`` f64 ``) = `` 3 ``

## What to check

- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match
- `` mean `` (`` f64 ``) = `` 0.4 ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10
- `` variance `` (`` f64 ``) = `` 0.04 ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10

## Reference

- Example `` math.statistics.probability.continuous_moments.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.statistics.probability.continuous_moments ``
