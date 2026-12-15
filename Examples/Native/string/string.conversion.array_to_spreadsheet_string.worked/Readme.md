# Array To Spreadsheet String — String

[Open the diagram](array_to_spreadsheet_string.frog)

With array = 2 x 2 array, format = "%.;%d", delimiter = ";", Run displays string = "1;2\r\n3;4\r\n".

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-array `` (`` i32 ``) = `` {"shape":[2,2],"values":["1","2","3","4"]} ``
- `` input-format `` (`` string ``) = `` "%.;%d" ``
- `` input-delimiter `` (`` string ``) = `` ";" ``

## What to check

- `` string `` (`` string ``) = `` "1;2\u000d\u000a3;4\u000d\u000a" ``  
  Exact match

## Reference

- Example `` string.conversion.array_to_spreadsheet_string.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.conversion.array_to_spreadsheet_string ``
