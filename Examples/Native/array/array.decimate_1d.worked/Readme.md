# Decimate 1D Array

[Open the diagram](decimate_1d.frog)

Split [1,2,3,4,5,6] into two alternating streams. Read [1,3,5] and [2,4,6] at their terminals.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-array `` (`` i32 ``) = `` {"shape":[6],"values":["1","2","3","4","5","6"]} ``

## What to check

- `` first `` (`` array<i32> ``) = `` [1,3,5] ``  
  Exact match
- `` second `` (`` array<i32> ``) = `` [2,4,6] ``  
  Exact match

## Reference

- Example `` array.decimate_1d.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` array.decimate_1d ``
