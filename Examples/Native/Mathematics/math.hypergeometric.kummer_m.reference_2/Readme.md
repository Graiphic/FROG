# Kummer — reference 2

[Open the diagram](main.frog)

Evaluates ordinary confluent hypergeometric M=1F1, not M/Gamma(b).

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` 0.1 ``
- `` input-a `` (`` f64 ``) = `` 1 ``
- `` input-b `` (`` f64 ``) = `` 1 ``

## What to check

- `` output-value `` (`` f64 ``) = `` 1.105170918075647630946638823458779657741663416374219621 ``  
  Absolute tolerance 2e-11, relative tolerance 2e-11

## Reference

- Example `` math.hypergeometric.kummer_m.reference_2 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.hypergeometric.kummer_m ``
