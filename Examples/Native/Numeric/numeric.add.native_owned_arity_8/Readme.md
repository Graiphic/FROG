# Add — arity 8 — native owned arity 8

[Open the diagram](main.frog)

Sum 8 inputs in port order. Compare the first two elements of the resulting array.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` Array `` (`` frog.array<i32,rank=1> ``) = `` [1,2] ``
- `` b `` (`` i32 ``) = `` 2 ``
- `` in 3 `` (`` i32 ``) = `` 3 ``
- `` in 4 `` (`` i32 ``) = `` 4 ``
- `` in 5 `` (`` i32 ``) = `` 5 ``
- `` in 6 `` (`` i32 ``) = `` 6 ``
- `` in 7 `` (`` i32 ``) = `` 7 ``
- `` in 8 `` (`` i32 ``) = `` 8 ``

## What to check

- `` Array `` [`` output-result ``] (`` array<i32> ``) = `` [36,37] ``  
  Exact match

## Reference

- Example `` numeric.add.native_owned_arity_8 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.add ``
