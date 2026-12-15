# Read an unnormalized binary String

[Open the diagram](main.frog)

Inspect the raw bytes. A NUL byte belongs to the data and contributes to the length.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` text `` (`` string ``) = `` "é" ``

## What to check

- `` result `` (`` array<u8> ``) = `` [169,195] ``  
  Exact match

## Reference

- Example `` numeric.conversion.string_to_byte_array.binary-intermediate ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.conversion.string_to_byte_array ``, `` string.reverse ``
