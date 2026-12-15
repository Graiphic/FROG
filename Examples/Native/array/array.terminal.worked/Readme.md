# Count front panel measurements

[Open the diagram](mesures-en-face-avant.frog)

Add a fourth value to [12, 14, 18] and watch the array size change.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` Readings `` (`` frog.array<i32,rank=1> ``) = `` [12,14,18] ``

## What to check

- `` Items `` [`` size ``] (`` i32 ``) = `` 3 ``  
  Exact match

## Reference

- Example `` array.terminal.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` array.terminal ``, `` array.size ``
