# Histogram

[Open the diagram](histogram.frog)

Count ten measurements in eight bins. The indicators show the counts and the eight bin centers.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[10],"values":["0","1","3","3","4","4","4","5","5","8"]} ``
- `` input-intervals `` (`` i32 ``) = `` 8 ``

## What to check

- `` counts `` (`` array<i32> ``) = `` [1,1,0,2,3,2,0,1] ``  
  Exact match
- `` centers `` (`` array<f64> ``) = `` [0.5,1.5,2.5,3.5,4.5,5.5,6.5,7.5] ``  
  Absolute tolerance 2e-11, relative tolerance 2e-11

## Reference

- Example `` math.statistics.histogram.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.statistics.histogram ``
