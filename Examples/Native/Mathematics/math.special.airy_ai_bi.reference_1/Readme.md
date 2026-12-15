# Airy Ai, Bi — reference 1

[Open the diagram](main.frog)

Returns both Airy functions on independent real F64 outputs ai and bi.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` 0.1 ``

## What to check

- `` output-ai `` (`` f64 ``) = `` 0.3292031299435381 ``  
  Absolute tolerance 5e-11, relative tolerance 5e-11
- `` output-bi `` (`` f64 ``) = `` 0.6598616901941893 ``  
  Absolute tolerance 5e-11, relative tolerance 5e-11

## Reference

- Example `` math.special.airy_ai_bi.reference_1 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.special.airy_ai_bi ``
