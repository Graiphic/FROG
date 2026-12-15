# Octal String To Number — String

[Open the diagram](octal_string_to_number.frog)

With value = "x 7!", offset = 2, default_value = 1, Run displays result = 7, offset_past_number = 3.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` string ``) = `` "x 7!" ``
- `` input-offset `` (`` i32 ``) = `` 2 ``
- `` input-default_value `` (`` i32 ``) = `` 1 ``

## What to check

- `` result `` (`` i32 ``) = `` 7 ``  
  Exact match
- `` offset_past_number `` (`` i32 ``) = `` 3 ``  
  Exact match

## Reference

- Example `` string.conversion.octal_string_to_number.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.conversion.octal_string_to_number ``
