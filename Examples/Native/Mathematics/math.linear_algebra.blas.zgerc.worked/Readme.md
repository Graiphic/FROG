# zgerc

[Open the diagram](zgerc.frog)

Conjugate the second vector in a complex rank-one update. For x = y = 1+i the only matrix entry becomes 2.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` c64 ``) = `` {"shape":[1,1],"values":["0"]} ``
- `` input-x `` (`` c64 ``) = `` {"shape":[1],"values":["1+1i"]} ``
- `` input-y `` (`` c64 ``) = `` {"shape":[1],"values":["1+1i"]} ``

## What to check

- `` result `` (`` array<c64,rank=2> ``) = `` {"elements":[{"imaginary":0,"real":2}],"shape":[1,1]} ``  
  Absolute tolerance 0, relative tolerance 0

## Reference

- Example `` math.linear_algebra.blas.zgerc.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.blas.zgerc ``
