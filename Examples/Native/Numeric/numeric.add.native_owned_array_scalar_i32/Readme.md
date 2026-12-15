# Add — array scalar i32

[Open the diagram](main.frog)

Add the scalar on the right to each element on the left.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` Array `` (`` frog.array<i32,rank=1> ``) = `` [1,2,3] ``
- `` b `` (`` i32 ``) = `` 10 ``

## What to check

- `` Array `` [`` output-result ``] (`` array<i32> ``) = `` [11,12,13] ``  
  Exact match

## Reference

- Example `` numeric.add.native_owned_array_scalar_i32 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.add ``
