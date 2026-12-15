# Max & Min — nan x

[Open the diagram](main.frog)

Compare both inputs and inspect the minimum and maximum in the common type.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` 0 ``
- `` input-y `` (`` f64 ``) = `` 5 ``

## What to check

- `` output-max `` (`` f64 ``) = `` 5 ``  
  Matching ieee bits
- `` output-min `` (`` f64 ``) = `` 5 ``  
  Matching ieee bits

## Reference

- Example `` numeric.max_min.nan_x ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.max_min ``, `` numeric.divide ``
