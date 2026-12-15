# Scale by a rounded power of two — negative two half

[Open the diagram](main.frog)

Round the exponent to the nearest integer, breaking ties toward even. Scale 8 by the corresponding power of two.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` 8 ``
- `` input-n `` (`` f64 ``) = `` -2.5 ``

## What to check

- `` result `` (`` f64 ``) = `` 2 ``  
  Matching ieee bits

## Reference

- Example `` numeric.scale_power_two.negative-two-half ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.scale_power_two ``
