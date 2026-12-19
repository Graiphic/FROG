# Evaluate a cylindrical Hankel function

[Open the diagram](evaluer-une-fonction-de-hankel-cylindrique.frog)

Read the real and imaginary parts at argument 2 and order zero.

## Try it

Run the example in Studio with x = 2, order v = 0 and type = 0. Compare the real and imaginary parts of Value with the values below. Use a floating-point order for this cylindrical function.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` 2.0 ``
- `` input-v `` (`` f64 ``) = `` 0 ``
- `` input-type `` (`` i32 ``) = `` 0 ``

## What to check

- `` Value `` [`` value ``] (`` c64 ``) = `` {"imaginary":0.5103756726497451,"real":0.22389077914123567} ``  
  Absolute tolerance 1e-07, relative tolerance 2e-07

## Reference

- Example `` math.special.hankel_cyl.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` simulation ``
- Palette `` math.special.hankel_cyl ``
