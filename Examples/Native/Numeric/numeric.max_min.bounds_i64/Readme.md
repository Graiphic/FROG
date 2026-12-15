# Max & Min — bounds i64

[Open the diagram](main.frog)

Compare both inputs and inspect the minimum and maximum in the common type.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` i64 ``) = `` {"initial_value":"-9223372036854775808","numeric_value_present":true} ``
- `` input-y `` (`` i64 ``) = `` {"initial_value":"9223372036854775807","numeric_value_present":true} ``

## What to check

- `` output-max `` (`` i64 ``) = `` 9223372036854775807 ``  
  Exact match
- `` output-min `` (`` i64 ``) = `` -9223372036854775808 ``  
  Exact match

## Reference

- Example `` numeric.max_min.bounds_i64 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.max_min ``
