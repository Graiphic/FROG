# zherk

[Open the diagram](zherk.frog)

Compute a one-by-one Hermitian rank-k product using the real-valued complex entry 2. The Hermitian product is 4.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` c64 ``) = `` {"shape":[1,1],"values":["2"]} ``
- `` input-c `` (`` c64 ``) = `` {"shape":[1,1],"values":["0"]} ``
- `` input-alpha `` (`` f64 ``) = `` 1 ``
- `` input-beta `` (`` f64 ``) = `` 0 ``
- `` input-operation_a `` (`` i32 ``) = `` 0 ``
- `` input-matrix_c_type `` (`` i32 ``) = `` 3 ``

## What to check

- `` result `` (`` array<c64,rank=2> ``) = `` {"elements":[{"imaginary":0,"real":4}],"shape":[1,1]} ``  
  Absolute tolerance 0, relative tolerance 0

## Reference

- Example `` math.linear_algebra.blas.zherk.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.blas.zherk ``
