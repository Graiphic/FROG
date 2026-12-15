# Z Test

[Open the diagram](z_test.frog)

Test five observations against the stated mean and standard deviation. Inspect the one-sided probability and the decision at 5%.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[5],"values":["1.0","2.0","3.0","4.0","5.0"]} ``
- `` input-mean0 `` (`` f64 ``) = `` 2.0 ``
- `` input-alpha `` (`` f64 ``) = `` 0.05 ``
- `` input-alternative `` (`` i32 ``) = `` -1 ``
- `` input-std0 `` (`` f64 ``) = `` 2.23606797749979 ``

## What to check

- `` p_value `` (`` f64 ``) = `` 0.8413447460685428 ``  
  Absolute tolerance 2e-11, relative tolerance 2e-11
- `` reject `` (`` bool ``) = `` false ``  
  Exact match

## Reference

- Example `` math.statistics.hypothesis.z_test.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.statistics.hypothesis.z_test ``
