# Add — arity 5 — native owned arity 5

[Open the diagram](main.frog)

Sum 5 inputs in port order. Compare the first two elements of the resulting array.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` Array `` (`` frog.array<i32,rank=1> ``) = `` [1,2] ``
- `` b `` (`` i32 ``) = `` 2 ``
- `` in 3 `` (`` i32 ``) = `` 3 ``
- `` in 4 `` (`` i32 ``) = `` 4 ``
- `` in 5 `` (`` i32 ``) = `` 5 ``

## What to check

- `` Array `` [`` output-result ``] (`` array<i32> ``) = `` [15,16] ``  
  Exact match

## Reference

- Example `` numeric.add.native_owned_arity_5 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.add ``
