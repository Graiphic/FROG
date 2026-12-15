# Convert ASCII codes without rounding I64

[Open the diagram](main.frog)

The numeric overload preserves the exact I64 Array schema and order. ASCII codes 97 and 122 become 65 and 90. The unrelated exact integer 9007199254740993 remains unchanged.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` i64 ``) = `` {"shape":[3],"values":["97","9007199254740993","122"]} ``

## What to check

- `` result `` (`` array<i64> ``) = `` [65,9007199254740993,90] ``  
  Exact match

## Reference

- Example `` string.to-upper.exact-i64-array ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.to_upper ``
