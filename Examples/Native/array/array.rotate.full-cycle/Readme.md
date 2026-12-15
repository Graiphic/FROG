# Rotate 1D Array — full-cycle

[Open the diagram](main.frog)

Positive offset moves the last elements to the front. Negative offset rotates left. Complete cycles preserve values and order.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-array `` (`` i64 ``) = `` {"shape":[4],"values":["1","2","3","4"]} ``
- `` input-offset `` (`` i32 ``) = `` 8 ``

## What to check

- `` result `` (`` array<i64> ``) = `` [1,2,3,4] ``  
  Exact match

## Reference

- Example `` array.rotate.full-cycle ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` array.rotate_1d ``
