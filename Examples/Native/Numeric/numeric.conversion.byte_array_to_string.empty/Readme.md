# Numeric byte Array to String — empty

[Open the diagram](main.frog)

Inspect the raw bytes. A NUL byte belongs to the data and contributes to the length.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` u8 ``) = `` {"shape":[0],"values":[]} ``

## What to check

- `` result `` (`` string ``) = `` "" ``  
  Exact match

## Reference

- Example `` numeric.conversion.byte_array_to_string.empty ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.conversion.byte_array_to_string ``
