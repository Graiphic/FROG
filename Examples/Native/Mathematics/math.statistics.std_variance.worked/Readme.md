# Std Deviation and Variance

[Open the diagram](std_variance.frog)

With x = [7], weighting = 1, Run displays mean = 7, std_deviation = 0, variance = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[1],"values":["7"]} ``
- `` input-weighting `` (`` u16 ``) = `` 1 ``

## What to check

- `` mean `` (`` f64 ``) = `` 7 ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` std_deviation `` (`` f64 ``) = `` 0 ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` variance `` (`` f64 ``) = `` 0 ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12

## Reference

- Example `` math.statistics.std_variance.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.statistics.std_variance ``
