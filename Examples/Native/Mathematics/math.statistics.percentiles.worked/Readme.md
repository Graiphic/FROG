# Percentiles

[Open the diagram](percentiles.frog)

With x = [1, 3, 5], p = 50, Run displays percentile = 3, error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[3],"values":["1","3","5"]} ``
- `` input-p `` (`` f64 ``) = `` 50 ``

## What to check

- `` percentile `` (`` f64 ``) = `` 3 ``  
  Exact match
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.statistics.percentiles.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.statistics.percentiles ``
