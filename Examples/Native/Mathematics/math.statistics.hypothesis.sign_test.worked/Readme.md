# Sign Test

[Open the diagram](sign_test.frog)

With x = [1, 2, 3, 4, 5], median0 = 0.0, alpha = 0.1, Run displays reject = true, p_value = 0.0625, error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[5],"values":["1","2","3","4","5"]} ``
- `` input-median0 `` (`` f64 ``) = `` 0.0 ``
- `` input-alpha `` (`` f64 ``) = `` 0.1 ``

## What to check

- `` reject `` (`` bool ``) = `` true ``  
  Exact match
- `` p_value `` (`` f64 ``) = `` 0.0625 ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.statistics.hypothesis.sign_test.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.statistics.hypothesis.sign_test ``
