# Add — rank2 i32

[Open the diagram](main.frog)

Compare the dimensions before and after the element-by-element sum.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` Array `` (`` frog.array<i32,rank=2> ``) = `` [1,2,3,4] ``
- `` b `` (`` i32 ``) = `` 10 ``

## What to check

- `` Array `` [`` output-result ``] (`` array<i32,rank=2> ``) = `` {"shape":[2,2],"elements":[11,12,13,14]} ``  
  Exact match

## Reference

- Example `` numeric.add.native_owned_rank2_i32 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.add ``
