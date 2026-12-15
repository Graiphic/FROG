# To Timestamp

[Open the diagram](to_timestamp.frog)

Convert one and a half seconds after the FROG timestamp epoch. Inspect the integer second and exact half-second fraction.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-number `` (`` f64 ``) = `` 1.5 ``

## What to check

- `` time_stamp `` (`` timestamp ``) = `` {"fraction":"9223372036854775808","seconds":"1"} ``  
  Exact match

## Reference

- Example `` timestamp.to_timestamp.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` timestamp.to_timestamp ``
