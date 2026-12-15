# Search And Replace Pattern

[Open the diagram](search_replace_pattern.frog)

With value = "a12b34c", regular_expression = "[0-9]+", replace_string = "#", replace_all = false, Run displays result = "a#b34c", offset_past_match = 2.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` string ``) = `` "a12b34c" ``
- `` input-regular_expression `` (`` string ``) = `` "[0-9]+" ``
- `` input-replace_string `` (`` string ``) = `` "#" ``
- `` input-replace_all `` (`` bool ``) = `` false ``

## What to check

- `` result `` (`` string ``) = `` "a#b34c" ``  
  Exact match
- `` offset_past_match `` (`` i32 ``) = `` 2 ``  
  Exact match

## Reference

- Example `` string.search_replace_pattern.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.search_replace_pattern ``
