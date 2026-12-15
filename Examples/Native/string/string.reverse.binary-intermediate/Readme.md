# Reverse bytes without repairing UTF-8

[Open the diagram](main.frog)

Reverse moves bytes, not Unicode characters. Reversing the UTF-8 encoding of é creates bytes 169, 195. The next real function reads this binary intermediate as U8. No invalid UTF-8 string is saved as a literal.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` string ``) = `` "é" ``

## What to check

- `` result `` (`` array<u8> ``) = `` [169,195] ``  
  Exact match

## Reference

- Example `` string.reverse.binary-intermediate ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.reverse ``, `` array.conversion.string_to_byte_array ``
