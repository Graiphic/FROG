# Add — f64 left fold

[Open the diagram](main.frog)

Add 10¹⁶ and −10¹⁶ first. Adding 1 to their sum gives 1.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` Array `` (`` frog.array<f64,rank=1> ``) = `` [1e+16] ``
- `` b `` (`` f64 ``) = `` -1e+16 ``
- `` in 3 `` (`` f64 ``) = `` 1 ``

## What to check

- `` Array `` [`` output-result ``] (`` array<f64> ``) = `` [1] ``  
  Matching ieee bits

## Reference

- Example `` numeric.add.native_owned_f64_left_fold ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.add ``
