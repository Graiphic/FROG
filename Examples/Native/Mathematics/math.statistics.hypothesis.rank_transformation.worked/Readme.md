# Rank Transformation

[Open the diagram](rank_transformation.frog)

With x = [10, 30, 20, 20], Run displays ranks = 4 array, t_sum = 6.0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[4],"values":["10","30","20","20"]} ``

## What to check

- `` ranks `` (`` array<f64> ``) = `` {"elements":[1,4,2.5,2.5],"shape":[4]} ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10
- `` t_sum `` (`` f64 ``) = `` 6.0 ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10

## Reference

- Example `` math.statistics.hypothesis.rank_transformation.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.statistics.hypothesis.rank_transformation ``
