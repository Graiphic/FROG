# Concatenate three Strings

[Open the diagram](main.frog)

The canonical persisted endpoint order a, b, input_3 controls concatenation. Geometry does not reorder bytes.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` string ``) = `` "F" ``
- `` input-b `` (`` string ``) = `` "RO" ``
- `` input-input_3 `` (`` string ``) = `` "G" ``

## What to check

- `` result `` (`` string ``) = `` "FROG" ``  
  Exact match

## Reference

- Example `` string.concatenate.three ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.concatenate ``
