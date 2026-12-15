# Correlation Coefficient (Spearman)

[Open the diagram](spearman.frog)

With x = [1, 2, 3], y = [12, 8, 4], Run displays r = -1, r_squared = 1.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[3],"values":["1","2","3"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[3],"values":["12","8","4"]} ``

## What to check

- `` r `` (`` f64 ``) = `` -1 ``  
  Exact match
- `` r_squared `` (`` f64 ``) = `` 1 ``  
  Exact match

## Reference

- Example `` math.statistics.spearman.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.statistics.spearman ``
