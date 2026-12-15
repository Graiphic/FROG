# Add — negative zero

[Open the diagram](main.frog)

Check the sign bit when adding two negative zeros.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` Array `` (`` frog.array<f64,rank=1> ``) = `` [-0.0] ``
- `` b `` (`` f64 ``) = `` -0.0 ``

## What to check

- `` Array `` [`` output-result ``] (`` array<f64> ``) = `` [-0] ``  
  Matching ieee bits

## Reference

- Example `` numeric.add.native_owned_negative_zero ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.add ``
