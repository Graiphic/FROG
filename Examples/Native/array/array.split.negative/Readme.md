# Split 1D Array — negative

[Open the diagram](main.frog)

The second array starts at the split index. Indices outside the array clamp to its ends. Elements are preserved.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-array `` (`` i32 ``) = `` {"shape":[4],"values":["1","2","3","4"]} ``
- `` input-index `` (`` i32 ``) = `` -1 ``

## What to check

- `` before `` (`` array<i32> ``) = `` [] ``  
  Exact match
- `` after `` (`` array<i32> ``) = `` [1,2,3,4] ``  
  Exact match

## Reference

- Example `` array.split.negative ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` array.split_1d ``
