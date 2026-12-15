# Discrete Moments

[Open the diagram](discrete_moments.frog)

With p = 0.3, Run displays error = 0, mean = 0.3, variance = 0.21.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-p `` (`` f64 ``) = `` 0.3 ``

## What to check

- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match
- `` mean `` (`` f64 ``) = `` 0.3 ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10
- `` variance `` (`` f64 ``) = `` 0.21 ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10

## Reference

- Example `` math.statistics.probability.discrete_moments.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.statistics.probability.discrete_moments ``
