# Remove Outlier

[Open the diagram](remove_outliers.frog)

Reject the sample 99 outside the supplied y interval [0,5] and retain the other three points with their original abscissas.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[4],"values":["0","1","2","3"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[4],"values":["1","2","99","3"]} ``
- `` input-weight `` (`` f64 ``) = `` {"shape":[4],"values":["1","1","1","1"]} ``
- `` input-range_type `` (`` u16 ``) = `` 0 ``
- `` input-range `` (`` f64 ``) = `` {"shape":[2],"values":["5","0"]} ``

## What to check

- `` y_out `` (`` array<f64> ``) = `` [1,2,3] ``  
  Absolute tolerance 0, relative tolerance 0
- `` x_out `` (`` array<f64> ``) = `` [0,1,3] ``  
  Absolute tolerance 0, relative tolerance 0
- `` outlier_indices `` (`` array<i32> ``) = `` [2] ``  
  Exact match

## Reference

- Example `` math.fitting.remove_outliers.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.fitting.remove_outliers ``
