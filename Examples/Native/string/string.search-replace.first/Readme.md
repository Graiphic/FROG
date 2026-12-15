# Search And Replace String — first

[Open the diagram](main.frog)

Check the replacement count and the byte offset in the result. A missing replacement deletes the match.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` string ``) = `` "red red" ``
- `` input-search_string `` (`` string ``) = `` "red" ``
- `` input-replace_string `` (`` string ``) = `` "blue" ``

## What to check

- `` text-result `` (`` string ``) = `` "blue red" ``  
  Exact match
- `` count-result `` (`` i32 ``) = `` 1 ``  
  Exact match
- `` offset-result `` (`` i32 ``) = `` 4 ``  
  Exact match
- `` error-status `` (`` bool ``) = `` false ``  
  Exact match
- `` error-code `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` string.search-replace.first ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.search_replace ``, `` cluster.unbundle ``
