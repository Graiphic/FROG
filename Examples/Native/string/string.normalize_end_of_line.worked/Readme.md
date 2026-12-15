# Normalize End Of Line

[Open the diagram](normalize_end_of_line.frog)

With value = "A\rB\nC\r\n", Run displays result = "A\r\nB\r\nC\r\n".

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` string ``) = `` "A\rB\nC\r\n" ``

## What to check

- `` result `` (`` string ``) = `` "A\u000d\u000aB\u000d\u000aC\u000d\u000a" ``  
  Exact match

## Reference

- Example `` string.normalize_end_of_line.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.normalize_end_of_line ``
