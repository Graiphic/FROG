# Exponential (Arg) -1 — near zero

[Open the diagram](main.frog)

Computes e raised to x minus one, retaining accuracy near zero.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` 1e-12 ``

## What to check

- `` output-result `` (`` f64 ``) = `` 1.0000000000005e-12 ``  
  Absolute tolerance 2e-27, relative tolerance 2e-27

## Reference

- Example `` math.exponential.exponential_minus_one.near_zero ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.exponential.exponential_minus_one ``
