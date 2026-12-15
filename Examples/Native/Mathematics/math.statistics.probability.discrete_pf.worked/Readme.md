# Discrete PF

[Open the diagram](discrete_pf.frog)

With p = 0.3, x = 1, Run displays error = 0, pf = 0.3.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-p `` (`` f64 ``) = `` 0.3 ``
- `` input-x `` (`` i32 ``) = `` 1 ``

## What to check

- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match
- `` pf `` (`` f64 ``) = `` 0.3 ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10

## Reference

- Example `` math.statistics.probability.discrete_pf.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.statistics.probability.discrete_pf ``
