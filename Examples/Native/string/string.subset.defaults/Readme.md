# String Subset — defaults

[Open the diagram](main.frog)

Offsets and length are bytes. Negative offset uses zero, absent length means the rest, and a nonpositive length produces an empty String.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` string ``) = `` "abcdef" ``

## What to check

- `` result `` (`` string ``) = `` "abcdef" ``  
  Exact match

## Reference

- Example `` string.subset.defaults ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.subset ``
