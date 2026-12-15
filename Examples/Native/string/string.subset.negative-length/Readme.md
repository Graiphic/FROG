# String Subset — negative-length

[Open the diagram](main.frog)

Offsets and length are bytes. Negative offset uses zero, absent length means the rest, and a nonpositive length produces an empty String.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` string ``) = `` "abcdef" ``
- `` input-offset `` (`` i32 ``) = `` 1 ``
- `` input-length `` (`` i32 ``) = `` -1 ``

## What to check

- `` result `` (`` string ``) = `` "" ``  
  Exact match

## Reference

- Example `` string.subset.negative-length ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.subset ``
