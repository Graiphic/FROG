# Add — arity 16 — native owned arity 16

[Open the diagram](main.frog)

Sum 16 inputs in port order. Compare the first two elements of the resulting array.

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
- `` in 9 `` (`` i32 ``) = `` 9 ``
- `` in 10 `` (`` i32 ``) = `` 10 ``
- `` in 11 `` (`` i32 ``) = `` 11 ``
- `` in 12 `` (`` i32 ``) = `` 12 ``
- `` in 13 `` (`` i32 ``) = `` 13 ``
- `` in 14 `` (`` i32 ``) = `` 14 ``
- `` in 15 `` (`` i32 ``) = `` 15 ``
- `` in 16 `` (`` i32 ``) = `` 16 ``

## What to check

- `` Array `` [`` output-result ``] (`` array<i32> ``) = `` [136,137] ``  
  Exact match

## Reference

- Example `` numeric.add.native_owned_arity_16 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.add ``
