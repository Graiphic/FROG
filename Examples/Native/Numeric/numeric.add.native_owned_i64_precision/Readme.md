# Add — i64 precision

[Open the diagram](main.frog)

Check that integer addition preserves the unit above 2⁵³.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` Array `` (`` frog.array<i64,rank=1> ``) = `` [9007199254740993] ``
- `` b `` (`` i64 ``) = `` 1 ``

## What to check

- `` Array `` [`` output-result ``] (`` array<i64> ``) = `` [9007199254740994] ``  
  Exact match

## Reference

- Example `` numeric.add.native_owned_i64_precision ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.add ``
