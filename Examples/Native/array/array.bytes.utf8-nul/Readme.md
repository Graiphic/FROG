# String bytes retain UTF-8 and NUL

[Open the diagram](main.frog)

This is a byte conversion, not Unicode character indexing. é, NUL and A produce bytes 195, 169, 0, 65.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-string `` (`` string ``) = `` "é\u0000A" ``

## What to check

- `` result `` (`` array<u8> ``) = `` [195,169,0,65] ``  
  Exact match

## Reference

- Example `` array.bytes.utf8-nul ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` array.conversion.string_to_byte_array ``
