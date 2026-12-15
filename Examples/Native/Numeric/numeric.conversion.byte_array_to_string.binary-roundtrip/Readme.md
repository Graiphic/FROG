# Preserve all bytes through both Numeric aliases

[Open the diagram](main.frog)

Inspect the raw bytes. A NUL byte belongs to the data and contributes to the length.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` u8 ``) = `` {"shape":[4],"values":["0","128","255","65"]} ``

## What to check

- `` result `` (`` array<u8> ``) = `` [0,128,255,65] ``  
  Exact match

## Reference

- Example `` numeric.conversion.byte_array_to_string.binary-roundtrip ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.conversion.byte_array_to_string ``, `` numeric.conversion.string_to_byte_array ``
