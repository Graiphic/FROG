# Reverse exact I64 elements

[Open the diagram](main.frog)

The operation reverses immutable elements without a floating-point conversion. The value 9007199254740993 remains exact.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-array `` (`` i64 ``) = `` {"shape":[3],"values":["9007199254740993","-2","7"]} ``

## What to check

- `` result `` (`` array<i64> ``) = `` [7,-2,9007199254740993] ``  
  Exact match

## Reference

- Example `` array.reverse.exact-i64 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` array.reverse_1d ``
