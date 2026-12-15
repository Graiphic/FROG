# Add — arrays i32

[Open the diagram](main.frog)

Match elements at the same position in two arrays of equal size.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` Array `` (`` frog.array<i32,rank=1> ``) = `` [1,2,3] ``
- `` Array `` (`` frog.array<i32,rank=1> ``) = `` [10,20,30] ``

## What to check

- `` Array `` [`` output-result ``] (`` array<i32> ``) = `` [11,22,33] ``  
  Exact match

## Reference

- Example `` numeric.add.native_owned_arrays_i32 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.add ``
