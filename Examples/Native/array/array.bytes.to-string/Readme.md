# Convert bytes including NUL to String

[Open the diagram](main.frog)

Byte Array To String preserves all bytes, including NUL. No C-string termination is used.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-array `` (`` u8 ``) = `` {"shape":[3],"values":["65","0","66"]} ``

## What to check

- `` result `` (`` string ``) = `` "A\u0000B" ``  
  Exact match

## Reference

- Example `` array.bytes.to-string ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` array.conversion.byte_array_to_string ``
