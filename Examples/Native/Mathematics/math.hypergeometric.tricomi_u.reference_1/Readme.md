# Tricomi — reference 1

[Open the diagram](main.frog)

Evaluates confluent hypergeometric U, a distinct solution from Kummer M. Never 1/M, 1-M or regularized M.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` 0.01 ``
- `` input-a `` (`` f64 ``) = `` 1 ``
- `` input-b `` (`` f64 ``) = `` 1 ``

## What to check

- `` output-value `` (`` f64 ``) = `` 4.078511443456425826642748748349806682068040904478682042 ``  
  Absolute tolerance 2e-11, relative tolerance 2e-11

## Reference

- Example `` math.hypergeometric.tricomi_u.reference_1 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.hypergeometric.tricomi_u ``
