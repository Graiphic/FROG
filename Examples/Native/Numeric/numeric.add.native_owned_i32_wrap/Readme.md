# Add — i32 wrap

[Open the diagram](main.frog)

Add at the signed 32-bit boundary and check the wrapped result.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` Array `` (`` frog.array<i32,rank=1> ``) = `` [2147483647] ``
- `` b `` (`` i32 ``) = `` 1 ``

## What to check

- `` Array `` [`` output-result ``] (`` array<i32> ``) = `` [-2147483648] ``  
  Exact match

## Reference

- Example `` numeric.add.native_owned_i32_wrap ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.add ``
