# Hessenberg

[Open the diagram](hessenberg.frog)

A two-by-two diagonal matrix already has Hessenberg form. Reduce the whole matrix and compare its entries.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` f64 ``) = `` {"shape":[2,2],"values":["2","0","0","3"]} ``
- `` input-index_low `` (`` i32 ``) = `` 0 ``
- `` input-index_high `` (`` i32 ``) = `` 1 ``

## What to check

- `` result `` (`` array<f64,rank=2> ``) = `` {"elements":[2,0,0,3],"shape":[2,2]} ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.hessenberg.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.hessenberg ``
