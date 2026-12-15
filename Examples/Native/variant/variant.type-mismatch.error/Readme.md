# Variant type mismatch is a normal error

[Open the diagram](main.frog)

A boxed String cannot be extracted as I32. The result is the I32 intrinsic default and an error status. No numeric parsing or reinterpretation is attempted. Native and historical Simulation currently have distinct error codes, so this example compares the shared status and data behavior.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` text `` (`` string ``) = `` "not an integer" ``
- `` input-type `` (`` i32 ``) = `` 17 ``

## What to check

- `` result `` (`` i32 ``) = `` 0 ``  
  Exact match
- `` error-status `` (`` bool ``) = `` true ``  
  Exact match

## Reference

- Example `` variant.type-mismatch.error ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` variant.to_data ``, `` variant.to_variant ``
