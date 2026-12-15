# Spreadsheet String To Array — Array

[Open the diagram](spreadsheet_string_to_array.frog)

Parse two lines of semicolon-separated decimal numbers into a 2 by 2 matrix.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-string `` (`` string ``) = `` "1;2\n3;4" ``
- `` input-format `` (`` string ``) = `` "%f" ``
- `` input-delimiter `` (`` string ``) = `` ";" ``
- `` input-array_type `` (`` f64 ``) = `` {"shape":[1,1],"values":["0"]} ``

## What to check

- `` array `` (`` array<f64,rank=2> ``) = `` {"elements":[1,2,3,4],"shape":[2,2]} ``  
  Exact match

## Reference

- Example `` array.conversion.spreadsheet_string_to_array.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` array.conversion.spreadsheet_string_to_array ``
