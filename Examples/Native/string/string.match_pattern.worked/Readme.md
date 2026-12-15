# Match Pattern

[Open the diagram](match_pattern.frog)

With value = "aaLEVEL", regular_expression = "^LEVEL", offset = 2, Run displays before_substring = "aa", match_substring = "LEVEL", after_substring = "", offset_past_match = 7.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` string ``) = `` "aaLEVEL" ``
- `` input-regular_expression `` (`` string ``) = `` "^LEVEL" ``
- `` input-offset `` (`` i32 ``) = `` 2 ``

## What to check

- `` before_substring `` (`` string ``) = `` "aa" ``  
  Exact match
- `` match_substring `` (`` string ``) = `` "LEVEL" ``  
  Exact match
- `` after_substring `` (`` string ``) = `` "" ``  
  Exact match
- `` offset_past_match `` (`` i32 ``) = `` 7 ``  
  Exact match

## Reference

- Example `` string.match_pattern.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.match_pattern ``
