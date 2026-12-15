# Reshape Array

[Open the diagram](reshape.frog)

Resize a one-dimensional I32 array from four values to two. The prefix [4, 8] remains.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-array `` (`` i32 ``) = `` {"shape":[4],"values":["4","8","12","16"]} ``
- `` input-dimension_size `` (`` i32 ``) = `` 2 ``

## What to check

- `` result `` (`` array<i32> ``) = `` [4,8] ``  
  Exact match

## Reference

- Example `` array.reshape.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` array.reshape ``
