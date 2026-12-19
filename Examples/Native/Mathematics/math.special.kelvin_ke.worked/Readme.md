# Inspect the Kelvin functions ker and kei

[Open the diagram](lire-les-composantes-de-kelvin-ker-et-kei.frog)

Identify ker and kei in the complex result for argument 2.

## Try it

Run the example in Studio with x = 2 and integer order n = 0. In Value, read ker as the real part and kei as the imaginary part. Check the minus sign on both components.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` 2.0 ``
- `` input-n `` (`` i32 ``) = `` 0 ``

## What to check

- `` Value `` [`` value ``] (`` c64 ``) = `` {"imaginary":-0.2024000677647042,"real":-0.041664513991509666} ``  
  Absolute tolerance 1e-07, relative tolerance 2e-07

## Reference

- Example `` math.special.kelvin_ke.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` simulation ``
- Palette `` math.special.kelvin_ke ``
