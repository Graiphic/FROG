# Numeric byte Array to String — utf8 nul

[Open the diagram](main.frog)

Inspect the raw bytes. A NUL byte belongs to the data and contributes to the length.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` u8 ``) = `` {"shape":[4],"values":["195","169","0","65"]} ``

## What to check

- `` result `` (`` string ``) = `` "é\u0000A" ``  
  Exact match

## Reference

- Example `` numeric.conversion.byte_array_to_string.utf8-nul ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.conversion.byte_array_to_string ``
