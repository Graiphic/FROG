# zher2k

[Open the diagram](zher2k.frog)

Add a complex matrix product to its Hermitian transpose using one-by-one matrices with real entries 2 and 3. The stored result is 12.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` c64 ``) = `` {"shape":[1,1],"values":["2"]} ``
- `` input-b `` (`` c64 ``) = `` {"shape":[1,1],"values":["3"]} ``
- `` input-c `` (`` c64 ``) = `` {"shape":[1,1],"values":["0"]} ``
- `` input-matrix_c_type `` (`` i32 ``) = `` 3 ``

## What to check

- `` result `` (`` array<c64,rank=2> ``) = `` {"elements":[{"imaginary":0,"real":12}],"shape":[1,1]} ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12

## Reference

- Example `` math.linear_algebra.blas.zher2k.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.blas.zher2k ``
