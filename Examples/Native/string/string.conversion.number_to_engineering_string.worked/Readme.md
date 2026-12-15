# Number To Engineering String — String

[Open the diagram](number_to_engineering_string.frog)

With value = 2.5, precision = 2, use_system_decimal_point = false, Run displays result = "2.50E+0".

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` f64 ``) = `` 2.5 ``
- `` input-precision `` (`` i32 ``) = `` 2 ``
- `` input-use_system_decimal_point `` (`` bool ``) = `` false ``

## What to check

- `` result `` (`` string ``) = `` "2.50E+0" ``  
  Exact match

## Reference

- Example `` string.conversion.number_to_engineering_string.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.conversion.number_to_engineering_string ``
