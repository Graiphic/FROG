# In Range

[Open the diagram](in_range.frog)

With upper_limit = 5, x = 8, lower_limit = 2, Run displays coerced = 5, in_range = false.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-upper_limit `` (`` f64 ``) = `` 5 ``
- `` input-x `` (`` f64 ``) = `` 8 ``
- `` input-lower_limit `` (`` f64 ``) = `` 2 ``

## What to check

- `` coerced `` (`` f64 ``) = `` 5 ``  
  Exact match
- `` in_range `` (`` bool ``) = `` false ``  
  Exact match

## Reference

- Example `` numeric.in_range.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.in_range ``
