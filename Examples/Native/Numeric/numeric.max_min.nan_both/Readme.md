# Max & Min — nan both

[Open the diagram](main.frog)

At X = 0, X / X feeds NaN to both inputs. Y is unused.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` 0 ``
- `` input-y `` (`` f64 ``) = `` 0 ``

## What to check

- `` output-max `` (`` f64 ``) = `` NaN ``  
  Nan
- `` output-min `` (`` f64 ``) = `` NaN ``  
  Nan

## Reference

- Example `` numeric.max_min.nan_both ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.max_min ``, `` numeric.divide ``
