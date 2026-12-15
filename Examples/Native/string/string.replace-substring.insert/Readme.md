# Replace Substring — insert

[Open the diagram](main.frog)

The offset and replacement length are bytes. Missing length uses the replacement byte count, zero inserts, and empty replacement deletes.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` string ``) = `` "abcdef" ``
- `` input-substring `` (`` string ``) = `` "XY" ``
- `` input-offset `` (`` i32 ``) = `` 2 ``
- `` input-length `` (`` i32 ``) = `` 0 ``

## What to check

- `` result `` (`` string ``) = `` "abXYcdef" ``  
  Exact match
- `` replaced `` (`` string ``) = `` "" ``  
  Exact match

## Reference

- Example `` string.replace-substring.insert ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.replace_substring ``
