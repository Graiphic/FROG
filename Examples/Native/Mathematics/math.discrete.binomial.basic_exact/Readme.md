# Binomial Coefficient — basic exact

[Open the diagram](main.frog)

Counts unordered selections of k distinct elements among n.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-n `` (`` u32 ``) = `` 5 ``
- `` input-k `` (`` u32 ``) = `` 2 ``

## What to check

- `` output-coefficient `` (`` f64 ``) = `` 10 ``  
  Matching ieee bits
- `` output-error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.discrete.binomial.basic_exact ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.discrete.binomial ``
