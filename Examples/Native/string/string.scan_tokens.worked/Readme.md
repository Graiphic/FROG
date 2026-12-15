# Scan Tokens

[Open the diagram](scan_tokens.frog)

With value = "abc", offset = 3, Run displays string_out = "abc", offset_past_token = -1, result = "", token_index = -2.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` string ``) = `` "abc" ``
- `` input-offset `` (`` i32 ``) = `` 3 ``

## What to check

- `` string_out `` (`` string ``) = `` "abc" ``  
  Exact match
- `` offset_past_token `` (`` i32 ``) = `` -1 ``  
  Exact match
- `` result `` (`` string ``) = `` "" ``  
  Exact match
- `` token_index `` (`` i32 ``) = `` -2 ``  
  Exact match

## Reference

- Example `` string.scan_tokens.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.scan_tokens ``
