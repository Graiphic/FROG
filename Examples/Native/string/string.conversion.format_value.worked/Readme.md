# Format Value

[Open the diagram](format_value.frog)

With value = -2.5, format_string = "%.;%f", initial_string = "prefix:", Run displays result = "prefix:-2.500000".

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` f64 ``) = `` -2.5 ``
- `` input-format_string `` (`` string ``) = `` "%.;%f" ``
- `` input-initial_string `` (`` string ``) = `` "prefix:" ``

## What to check

- `` result `` (`` string ``) = `` "prefix:-2.500000" ``  
  Exact match

## Reference

- Example `` string.conversion.format_value.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.conversion.format_value ``
