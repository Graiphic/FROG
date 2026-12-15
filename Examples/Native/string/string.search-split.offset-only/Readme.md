# Split String at a byte offset

[Open the diagram](main.frog)

When search String is unwired, the offset alone splits the value. No search token or Enter-like validation is fabricated.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` string ``) = `` "abcdef" ``
- `` input-offset `` (`` i32 ``) = `` 3 ``

## What to check

- `` before `` (`` string ``) = `` "abc" ``  
  Exact match
- `` rest `` (`` string ``) = `` "def" ``  
  Exact match
- `` offset `` (`` i32 ``) = `` 3 ``  
  Exact match

## Reference

- Example `` string.search-split.offset-only ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.search_split ``
