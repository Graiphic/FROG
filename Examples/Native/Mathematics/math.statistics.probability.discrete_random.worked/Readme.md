# Count discrete random samples

[Open the diagram](compter-quatre-tirages-discret.frog)

Keep the seed fixed and inspect the length of the result.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-reset `` (`` bool ``) = `` true ``
- `` input-samples `` (`` i32 ``) = `` 4 ``
- `` input-seed `` (`` i32 ``) = `` 123 ``
- `` input-p `` (`` f64 ``) = `` 0.5 ``

## What to check

- `` Diagnostic code `` [`` error ``] (`` i32 ``) = `` 0 ``  
  Exact match
- `` Items `` [`` size ``] (`` i32 ``) = `` 4 ``  
  Exact match

## Reference

- Example `` math.statistics.probability.discrete_random.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.statistics.probability.discrete_random ``, `` array.size ``
