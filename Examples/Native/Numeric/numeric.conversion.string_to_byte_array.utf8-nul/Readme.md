# Numeric String to byte Array — utf8 nul

[Open the diagram](main.frog)

Inspect the raw bytes. A NUL byte belongs to the data and contributes to the length.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` string ``) = `` "é\u0000A" ``

## What to check

- `` result `` (`` array<u8> ``) = `` [195,169,0,65] ``  
  Exact match

## Reference

- Example `` numeric.conversion.string_to_byte_array.utf8-nul ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.conversion.string_to_byte_array ``
