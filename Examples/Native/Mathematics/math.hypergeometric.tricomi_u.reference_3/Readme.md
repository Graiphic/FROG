# Tricomi — reference 3

[Open the diagram](main.frog)

Evaluates confluent hypergeometric U, a distinct solution from Kummer M. Never 1/M, 1-M or regularized M.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` 1 ``
- `` input-a `` (`` f64 ``) = `` 1 ``
- `` input-b `` (`` f64 ``) = `` 1 ``

## What to check

- `` output-value `` (`` f64 ``) = `` 0.5963473623231940743410784993692793760741778601525487816 ``  
  Absolute tolerance 2e-11, relative tolerance 2e-11

## Reference

- Example `` math.hypergeometric.tricomi_u.reference_3 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.hypergeometric.tricomi_u ``
