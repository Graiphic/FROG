# Spreadsheet String To Array — String

[Open the diagram](spreadsheet_string_to_array.frog)

With string = "3\t\t2\r\n", format = "%.;%d", delimiter = "\t", array_type = 0 x 0 array, Run displays array = 1 x 3 array.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-string `` (`` string ``) = `` "3\t\t2\r\n" ``
- `` input-format `` (`` string ``) = `` "%.;%d" ``
- `` input-delimiter `` (`` string ``) = `` "\t" ``
- `` input-array_type `` (`` i8 ``) = `` {"shape":[0,0],"values":[]} ``

## What to check

- `` array `` (`` array<i8,rank=2> ``) = `` {"elements":[3,0,2],"shape":[1,3]} ``  
  Exact match

## Reference

- Example `` string.conversion.spreadsheet_string_to_array.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.conversion.spreadsheet_string_to_array ``
