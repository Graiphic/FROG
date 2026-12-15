# Evaluate a spherical Hankel function

[Open the diagram](evaluer-une-fonction-de-hankel-spherique.frog)

Compare the components of the order-zero result at argument 2.

## Try it

Use the example runner in simulation. Studio 0.0.11.150 blocks Run for this operation before compilation.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` 2.0 ``
- `` input-n `` (`` i32 ``) = `` 0 ``
- `` input-type `` (`` i32 ``) = `` 0 ``

## What to check

- `` Value `` [`` value ``] (`` c64 ``) = `` {"imaginary":0.2080734182735712,"real":0.45464871341284085} ``  
  Absolute tolerance 1e-07, relative tolerance 2e-07

## Reference

- Example `` math.special.hankel_sph.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` simulation ``
- Palette `` math.special.hankel_sph ``
