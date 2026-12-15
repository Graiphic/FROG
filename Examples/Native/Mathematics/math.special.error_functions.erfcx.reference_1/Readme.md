# Scaled ErfC — reference 1

[Open the diagram](main.frog)

Evaluates erfcx(q)=exp(q*q)*erfc(q) with a dedicated stable algorithm, avoiding infinity*0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` -2 ``

## What to check

- `` output-result `` (`` f64 ``) = `` 0.25539567631050575 ``  
  Absolute tolerance 2e-13, relative tolerance 2e-13

## Reference

- Example `` math.special.error_functions.erfcx.reference_1 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.special.error_functions.erfcx ``
