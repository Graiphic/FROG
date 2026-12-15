# Replace Substring — delete

[Open the diagram](main.frog)

The offset and replacement length are bytes. Missing length uses the replacement byte count, zero inserts, and empty replacement deletes.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` string ``) = `` "abcdef" ``
- `` input-offset `` (`` i32 ``) = `` 2 ``
- `` input-length `` (`` i32 ``) = `` 2 ``

## What to check

- `` result `` (`` string ``) = `` "abef" ``  
  Exact match
- `` replaced `` (`` string ``) = `` "cd" ``  
  Exact match

## Reference

- Example `` string.replace-substring.delete ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.replace_substring ``
