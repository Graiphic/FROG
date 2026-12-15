# Add — arity 3 — native owned arity 3

[Open the diagram](main.frog)

Sum 3 inputs in port order. Compare the first two elements of the resulting array.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` Array `` (`` frog.array<i32,rank=1> ``) = `` [1,2] ``
- `` b `` (`` i32 ``) = `` 2 ``
- `` in 3 `` (`` i32 ``) = `` 3 ``

## What to check

- `` Array `` [`` output-result ``] (`` array<i32> ``) = `` [6,7] ``  
  Exact match

## Reference

- Example `` numeric.add.native_owned_arity_3 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.add ``
