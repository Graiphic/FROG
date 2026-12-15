# Scaled ErfC — reference 3

[Open the diagram](main.frog)

Evaluates erfcx(q)=exp(q*q)*erfc(q) with a dedicated stable algorithm, avoiding infinity*0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` -0.5 ``

## What to check

- `` output-result `` (`` f64 ``) = `` 0.6156903441929259 ``  
  Absolute tolerance 2e-13, relative tolerance 2e-13

## Reference

- Example `` math.special.error_functions.erfcx.reference_3 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.special.error_functions.erfcx ``
