# Correlation Test

[Open the diagram](correlation_test.frog)

With x = [1, 2, 3, 4, 5], y = [1, 4, 2, 5, 3], type = 0, alternative = 0, Run displays r = 0.5, p_value = 0.39100221895577025, reject = false, critical = 0.8783394481598046, error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[5],"values":["1","2","3","4","5"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[5],"values":["1","4","2","5","3"]} ``
- `` input-type `` (`` u16 ``) = `` 0 ``
- `` input-alternative `` (`` i32 ``) = `` 0 ``

## What to check

- `` r `` (`` f64 ``) = `` 0.5 ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10
- `` p_value `` (`` f64 ``) = `` 0.39100221895577025 ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10
- `` reject `` (`` bool ``) = `` false ``  
  Exact match
- `` critical `` (`` f64 ``) = `` 0.8783394481598046 ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.statistics.hypothesis.correlation_test.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.statistics.hypothesis.correlation_test ``
