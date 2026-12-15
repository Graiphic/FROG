# Array To Spreadsheet String — Array

[Open the diagram](array_to_spreadsheet_string.frog)

With array = [9007199254740993, 18446744073709551615], format = "%u", delimiter = ",", Run displays string = "9007199254740993,18446744073709551615\r\n".

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-array `` (`` u64 ``) = `` {"shape":[2],"values":["9007199254740993","18446744073709551615"]} ``
- `` input-format `` (`` string ``) = `` "%u" ``
- `` input-delimiter `` (`` string ``) = `` "," ``

## What to check

- `` string `` (`` string ``) = `` "9007199254740993,18446744073709551615\u000d\u000a" ``  
  Exact match

## Reference

- Example `` array.conversion.array_to_spreadsheet_string.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` array.conversion.array_to_spreadsheet_string ``
