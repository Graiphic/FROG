# Skewness and Kurtosis

[Open the diagram](skewness_kurtosis.frog)

With x = [1, 2, 3, 4], weighting = 0, Run displays skewness = 0, kurtosis = 1.8, error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[4],"values":["1","2","3","4"]} ``
- `` input-weighting `` (`` u16 ``) = `` 0 ``

## What to check

- `` skewness `` (`` f64 ``) = `` 0 ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` kurtosis `` (`` f64 ``) = `` 1.8 ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.statistics.skewness_kurtosis.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.statistics.skewness_kurtosis ``
