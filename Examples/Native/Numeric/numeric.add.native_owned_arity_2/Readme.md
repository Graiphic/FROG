# Add — arity 2 — native owned arity 2

[Open the diagram](main.frog)

Sum 2 inputs in port order. Compare the first two elements of the resulting array.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` Array `` (`` frog.array<i32,rank=1> ``) = `` [1,2] ``
- `` b `` (`` i32 ``) = `` 2 ``

## What to check

- `` Array `` [`` output-result ``] (`` array<i32> ``) = `` [3,4] ``  
  Exact match

## Reference

- Example `` numeric.add.native_owned_arity_2 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.add ``
