# Mode

[Open the diagram](mode.frog)

With x = [4, 4, 4], intervals = 100, Run displays mode = 4, error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[3],"values":["4","4","4"]} ``
- `` input-intervals `` (`` i32 ``) = `` 100 ``

## What to check

- `` mode `` (`` f64 ``) = `` 4 ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.statistics.mode.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.statistics.mode ``
