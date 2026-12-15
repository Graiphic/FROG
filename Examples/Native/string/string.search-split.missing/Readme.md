# Search/Split String — missing

[Open the diagram](main.frog)

An exact byte substring search returns the prefix and matching suffix. A missing match returns offset -1 and an empty matching suffix.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` string ``) = `` "abcdef" ``
- `` input-search_string `` (`` string ``) = `` "xy" ``

## What to check

- `` before `` (`` string ``) = `` "abcdef" ``  
  Exact match
- `` rest `` (`` string ``) = `` "" ``  
  Exact match
- `` offset `` (`` i32 ``) = `` -1 ``  
  Exact match

## Reference

- Example `` string.search-split.missing ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.search_split ``
