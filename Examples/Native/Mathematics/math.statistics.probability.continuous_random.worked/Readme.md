# Count continuous random samples

[Open the diagram](compter-quatre-tirages-continu.frog)

Use the saved seed and check the number of values drawn.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-reset `` (`` bool ``) = `` true ``
- `` input-samples `` (`` i32 ``) = `` 4 ``
- `` input-seed `` (`` i32 ``) = `` 123 ``
- `` input-a `` (`` f64 ``) = `` 2 ``
- `` input-b `` (`` f64 ``) = `` 3 ``

## What to check

- `` Diagnostic code `` [`` error ``] (`` i32 ``) = `` 0 ``  
  Exact match
- `` Items `` [`` size ``] (`` i32 ``) = `` 4 ``  
  Exact match

## Reference

- Example `` math.statistics.probability.continuous_random.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.statistics.probability.continuous_random ``, `` array.size ``
