# Add — logical i128 then f64

[Open the diagram](main.frog)

Trace the promotion of the mixed signed and unsigned operands to double precision.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` Array `` (`` frog.array<i64,rank=1> ``) = `` [1] ``
- `` b `` (`` u64 ``) = `` 2 ``
- `` in 3 `` (`` f64 ``) = `` 0.5 ``

## What to check

- `` Array `` [`` output-result ``] (`` array<f64> ``) = `` [3.5] ``  
  Exact match

## Reference

- Example `` numeric.add.native_owned_logical_i128_then_f64 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.add ``
