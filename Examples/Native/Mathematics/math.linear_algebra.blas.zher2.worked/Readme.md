# zher2

[Open the diagram](zher2.frog)

Apply both conjugate outer products to a zero matrix. With identical vectors 1+i, their sum is 4.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` c64 ``) = `` {"shape":[1,1],"values":["0"]} ``
- `` input-x `` (`` c64 ``) = `` {"shape":[1],"values":["1+1i"]} ``
- `` input-y `` (`` c64 ``) = `` {"shape":[1],"values":["1+1i"]} ``
- `` input-matrix_a_type `` (`` i32 ``) = `` 3 ``

## What to check

- `` result `` (`` array<c64,rank=2> ``) = `` {"elements":[{"imaginary":0,"real":4}],"shape":[1,1]} ``  
  Absolute tolerance 0, relative tolerance 0

## Reference

- Example `` math.linear_algebra.blas.zher2.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.blas.zher2 ``
