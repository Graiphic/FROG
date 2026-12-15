# MSE

[Open the diagram](mse.frog)

With x = [1, 4], y = [3, 2], Run displays mse = 4, error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[2],"values":["1","4"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[2],"values":["3","2"]} ``

## What to check

- `` mse `` (`` f64 ``) = `` 4 ``  
  Exact match
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.statistics.mse.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.statistics.mse ``
