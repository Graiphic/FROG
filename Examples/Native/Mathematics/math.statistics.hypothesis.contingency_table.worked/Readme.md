# Contingency Table

[Open the diagram](contingency_table.frog)

Compare the paired counts [[10,20],[20,10]]. The chi-square statistic is approximately 6.667 and its upper-tail probability is about 0.00982.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` i32 ``) = `` {"shape":[2,2],"values":["10","20","20","10"]} ``

## What to check

- `` chi_square `` (`` f64 ``) = `` 6.666666666666667 ``  
  Absolute tolerance 2e-11, relative tolerance 2e-11
- `` p_value `` (`` f64 ``) = `` 0.009823274507519242 ``  
  Absolute tolerance 2e-11, relative tolerance 2e-11

## Reference

- Example `` math.statistics.hypothesis.contingency_table.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.statistics.hypothesis.contingency_table ``
