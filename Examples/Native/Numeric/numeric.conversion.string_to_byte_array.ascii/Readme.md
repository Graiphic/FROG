# Numeric String to byte Array — ascii

[Open the diagram](main.frog)

Inspect the raw bytes. A NUL byte belongs to the data and contributes to the length.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` string ``) = `` "FROG" ``

## What to check

- `` result `` (`` array<u8> ``) = `` [70,82,79,71] ``  
  Exact match

## Reference

- Example `` numeric.conversion.string_to_byte_array.ascii ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.conversion.string_to_byte_array ``
