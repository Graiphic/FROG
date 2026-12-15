# QZ

[Open the diagram](qz.frog)

Decompose two diagonal matrices with B equal to the identity. Inspect the two real Schur factors.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` f64 ``) = `` {"shape":[2,2],"values":["2","0","0","3"]} ``
- `` input-b `` (`` f64 ``) = `` {"shape":[2,2],"values":["1","0","0","1"]} ``
- `` input-decomposition_type `` (`` i32 ``) = `` 0 ``
- `` input-order `` (`` u16 ``) = `` 0 ``

## What to check

- `` s `` (`` array<f64,rank=2> ``) = `` {"elements":[2,0,0,3],"shape":[2,2]} ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12
- `` t `` (`` array<f64,rank=2> ``) = `` {"elements":[1,0,0,1],"shape":[2,2]} ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.qz.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.qz ``
