# Inspect the Kelvin functions ber and bei

[Open the diagram](lire-les-composantes-de-kelvin-ber-et-bei.frog)

Identify ber and bei in the complex result for argument 2.

## Try it

Use the example runner in simulation. Studio 0.0.11.150 blocks Run for this operation before compilation.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` 2.0 ``
- `` input-n `` (`` i32 ``) = `` 0 ``

## What to check

- `` Value `` [`` value ``] (`` c64 ``) = `` {"imaginary":0.9722916273066614,"real":0.7517341827138082} ``  
  Absolute tolerance 1e-07, relative tolerance 2e-07

## Reference

- Example `` math.special.kelvin_be.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` simulation ``
- Palette `` math.special.kelvin_be ``
