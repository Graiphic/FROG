# zhemm

[Open the diagram](zhemm.frog)

Multiply a Hermitian diagonal matrix by the identity, using complex storage. The diagonal is unchanged.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` c64 ``) = `` {"shape":[2,2],"values":["2","0","0","3"]} ``
- `` input-b `` (`` c64 ``) = `` {"shape":[2,2],"values":["1","0","0","1"]} ``
- `` input-c `` (`` c64 ``) = `` {"shape":[2,2],"values":["0","0","0","0"]} ``

## What to check

- `` result `` (`` array<c64,rank=2> ``) = `` {"elements":[{"imaginary":0,"real":2},{"imaginary":0,"real":0},{"imaginary":0,"real":0},{"imaginary":0,"real":3}],"shape":[2,2]} ``  
  Absolute tolerance 0, relative tolerance 0

## Reference

- Example `` math.linear_algebra.blas.zhemm.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.blas.zhemm ``
