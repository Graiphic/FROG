# zher

[Open the diagram](zher.frog)

Perform a Hermitian rank-one update of a one-by-one matrix. The squared magnitude of 1+i is 2.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` c64 ``) = `` {"shape":[1,1],"values":["0"]} ``
- `` input-x `` (`` c64 ``) = `` {"shape":[1],"values":["1+1i"]} ``
- `` input-alpha `` (`` f64 ``) = `` 1 ``
- `` input-matrix_a_type `` (`` i32 ``) = `` 3 ``

## What to check

- `` result `` (`` array<c64,rank=2> ``) = `` {"elements":[{"imaginary":0,"real":2}],"shape":[1,1]} ``  
  Absolute tolerance 0, relative tolerance 0

## Reference

- Example `` math.linear_algebra.blas.zher.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.blas.zher ``
