# T Test

[Open the diagram](t_test.frog)

Test the sample [1,2,3,4,5] against mean 2 using the displayed one-sided alternative. The p-value is about 0.885 and the null hypothesis is retained at 5%.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[5],"values":["1.0","2.0","3.0","4.0","5.0"]} ``
- `` input-mean0 `` (`` f64 ``) = `` 2.0 ``
- `` input-alpha `` (`` f64 ``) = `` 0.05 ``
- `` input-alternative `` (`` i32 ``) = `` -1 ``

## What to check

- `` p_value `` (`` f64 ``) = `` 0.8849001794597506 ``  
  Absolute tolerance 2e-11, relative tolerance 2e-11
- `` reject `` (`` bool ``) = `` false ``  
  Exact match

## Reference

- Example `` math.statistics.hypothesis.t_test.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.statistics.hypothesis.t_test ``
