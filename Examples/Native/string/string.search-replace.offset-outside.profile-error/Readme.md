# Search And Replace String — offset-outside.profile-error

[Open the diagram](main.frog)

Check the replacement count and the byte offset in the result. A missing replacement deletes the match.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` string ``) = `` "red red" ``
- `` input-search_string `` (`` string ``) = `` "red" ``
- `` input-replace_string `` (`` string ``) = `` "blue" ``
- `` input-offset `` (`` i32 ``) = `` 99 ``

## What to check

- `` text-result `` (`` string ``) = `` "red red" ``  
  Exact match
- `` count-result `` (`` i32 ``) = `` 0 ``  
  Exact match
- `` offset-result `` (`` i32 ``) = `` -1 ``  
  Exact match
- `` error-status `` (`` bool ``) = `` true ``  
  Exact match
- `` error-code `` (`` i32 ``) = `` 1 ``  
  Exact match

## Reference

- Example `` string.search-replace.offset-outside.profile-error ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.search_replace ``, `` cluster.unbundle ``
