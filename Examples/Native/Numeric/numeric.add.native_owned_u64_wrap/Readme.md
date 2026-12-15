# Add — u64 wrap

[Open the diagram](main.frog)

Adding 1 to the maximum unsigned 64-bit value wraps the result to 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` Array `` (`` frog.array<u64,rank=1> ``) = `` [18446744073709551615] ``
- `` b `` (`` u64 ``) = `` 1 ``

## What to check

- `` Array `` [`` output-result ``] (`` array<u64> ``) = `` [0] ``  
  Exact match

## Reference

- Example `` numeric.add.native_owned_u64_wrap ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.add ``
