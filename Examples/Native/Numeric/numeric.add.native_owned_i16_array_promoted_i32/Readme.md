# Add — i16 array promoted i32

[Open the diagram](main.frog)

Add in 32-bit precision while keeping the original array of 16-bit integers.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` Array `` (`` frog.array<i16,rank=1> ``) = `` [300] ``
- `` b `` (`` i32 ``) = `` 70000 ``

## What to check

- `` Array `` [`` output-result ``] (`` array<i32> ``) = `` [70300] ``  
  Exact match

## Reference

- Example `` numeric.add.native_owned_i16_array_promoted_i32 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.add ``
