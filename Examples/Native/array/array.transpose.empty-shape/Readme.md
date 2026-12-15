# Transpose an empty rectangular shape

[Open the diagram](main.frog)

An empty Array still has two distinct dimensions. Shape [0,3] becomes [3,0], without allocating elements or losing its rank.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-array `` (`` i32 ``) = `` {"shape":[0,3],"values":[]} ``

## What to check

- `` result `` (`` array<i32,rank=2> ``) = `` {"shape":[3,0],"elements":[]} ``  
  Exact match

## Reference

- Example `` array.transpose.empty-shape ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` array.transpose_2d ``
