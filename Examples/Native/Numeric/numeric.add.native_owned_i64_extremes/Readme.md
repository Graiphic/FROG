# Add — i64 extremes

[Open the diagram](main.frog)

Check the wrapped signed result at the limits of a 64-bit integer.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` Array `` (`` frog.array<i64,rank=1> ``) = `` [-9223372036854775808,9223372036854775807] ``
- `` b `` (`` i64 ``) = `` 1 ``

## What to check

- `` Array `` [`` output-result ``] (`` array<i64> ``) = `` [-9223372036854775807,-9223372036854775808] ``  
  Exact match

## Reference

- Example `` numeric.add.native_owned_i64_extremes ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.add ``
