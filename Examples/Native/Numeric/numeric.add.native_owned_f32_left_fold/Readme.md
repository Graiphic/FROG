# Add — f32 left fold

[Open the diagram](main.frog)

Single precision rounds each sum. The first addition rounds 2²⁴ + 1 to 2²⁴.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` Array `` (`` frog.array<f32,rank=1> ``) = `` [16777216.0] ``
- `` b `` (`` f32 ``) = `` 1 ``
- `` in 3 `` (`` f32 ``) = `` -16777216.0 ``

## What to check

- `` Array `` [`` output-result ``] (`` array<f32> ``) = `` [0] ``  
  Matching ieee bits

## Reference

- Example `` numeric.add.native_owned_f32_left_fold ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.add ``
