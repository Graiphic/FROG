# Floating String To Number — String

[Open the diagram](floating_string_to_number.frog)

With value = "12.5tail", default_value = 0, use_system_decimal_point = false, Run displays result = 12.5, offset_past_number = 4.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` string ``) = `` "12.5tail" ``
- `` input-default_value `` (`` f64 ``) = `` 0 ``
- `` input-use_system_decimal_point `` (`` bool ``) = `` false ``

## What to check

- `` result `` (`` f64 ``) = `` 12.5 ``  
  Exact match
- `` offset_past_number `` (`` i32 ``) = `` 4 ``  
  Exact match

## Reference

- Example `` string.conversion.floating_string_to_number.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.conversion.floating_string_to_number ``
