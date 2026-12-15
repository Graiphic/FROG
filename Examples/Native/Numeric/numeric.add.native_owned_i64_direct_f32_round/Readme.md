# Add — i64 direct f32 round

[Open the diagram](main.frog)

Direct rounding to binary32 gives 0x5e800001. Rounding via binary64 would change the low bit.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` Array `` (`` frog.array<i64,rank=1> ``) = `` [4611686293305294849] ``
- `` b `` (`` f32 ``) = `` 0 ``

## What to check

- `` Array `` [`` output-result ``] (`` array<f32> ``) = `` [4611686568183201792] ``  
  Matching ieee bits

## Reference

- Example `` numeric.add.native_owned_i64_direct_f32_round ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.add ``
