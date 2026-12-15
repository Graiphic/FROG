# Keep the initial value with zero iterations

[Open the diagram](main.frog)

Set the loop count to zero and inspect the initialized register at the exit.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` initial `` (`` i64 ``) = `` 10 ``
- `` count `` (`` i64 ``) = `` 0 ``

## What to check

- `` result `` (`` i64 ``) = `` 10 ``  
  Exact match

## Reference

- Example `` structure.for.zero_iterations ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` structures.for_loop ``, `` numeric.increment ``
