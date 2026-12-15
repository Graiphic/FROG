# Scan Value

[Open the diagram](scan_value.frog)

With value = "N:3;tail", format_string = "%.;N:%d;", default_value = 1, Run displays result = 3, output_string = "tail".

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` string ``) = `` "N:3;tail" ``
- `` input-format_string `` (`` string ``) = `` "%.;N:%d;" ``
- `` input-default_value `` (`` i32 ``) = `` 1 ``

## What to check

- `` result `` (`` i32 ``) = `` 3 ``  
  Exact match
- `` output_string `` (`` string ``) = `` "tail" ``  
  Exact match

## Reference

- Example `` string.conversion.scan_value.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.conversion.scan_value ``
