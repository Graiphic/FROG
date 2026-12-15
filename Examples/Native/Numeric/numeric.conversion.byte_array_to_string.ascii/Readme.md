# Numeric byte Array to String — ascii

[Open the diagram](main.frog)

Inspect the raw bytes. A NUL byte belongs to the data and contributes to the length.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` u8 ``) = `` {"shape":[4],"values":["70","82","79","71"]} ``

## What to check

- `` result `` (`` string ``) = `` "FROG" ``  
  Exact match

## Reference

- Example `` numeric.conversion.byte_array_to_string.ascii ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.conversion.byte_array_to_string ``
