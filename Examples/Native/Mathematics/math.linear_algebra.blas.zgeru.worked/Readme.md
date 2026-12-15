# zgeru

[Open the diagram](zgeru.frog)

Use an unconjugated complex outer product. Its single entry is (1+i) squared, or 2i.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` c64 ``) = `` {"shape":[1,1],"values":["0"]} ``
- `` input-x `` (`` c64 ``) = `` {"shape":[1],"values":["1+1i"]} ``
- `` input-y `` (`` c64 ``) = `` {"shape":[1],"values":["1+1i"]} ``

## What to check

- `` result `` (`` array<c64,rank=2> ``) = `` {"elements":[{"imaginary":2,"real":0}],"shape":[1,1]} ``  
  Absolute tolerance 0, relative tolerance 0

## Reference

- Example `` math.linear_algebra.blas.zgeru.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.blas.zgeru ``
