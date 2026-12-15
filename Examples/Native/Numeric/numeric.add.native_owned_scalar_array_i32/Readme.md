# Add — scalar array i32

[Open the diagram](main.frog)

Add the same scalar to each of the three array elements.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` a `` (`` i32 ``) = `` 10 ``
- `` Array `` (`` frog.array<i32,rank=1> ``) = `` [1,2,3] ``

## What to check

- `` Array `` [`` output-result ``] (`` array<i32> ``) = `` [11,12,13] ``  
  Exact match

## Reference

- Example `` numeric.add.native_owned_scalar_array_i32 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.add ``
