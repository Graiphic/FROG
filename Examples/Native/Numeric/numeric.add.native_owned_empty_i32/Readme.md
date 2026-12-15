# Add — empty i32

[Open the diagram](main.frog)

Check that the empty result retains its type and has zero elements.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` a `` (`` i32 ``) = `` 10 ``
- `` Array `` (`` frog.array<i32,rank=1> ``) = `` saved control value ``

## What to check

- `` Array `` [`` output-result ``] (`` array<i32> ``) = `` [] ``  
  Exact match

## Reference

- Example `` numeric.add.native_owned_empty_i32 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.add ``
