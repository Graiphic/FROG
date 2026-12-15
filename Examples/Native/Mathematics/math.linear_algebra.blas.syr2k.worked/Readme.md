# syr2k

[Open the diagram](syr2k.frog)

Form A times the identity plus its transpose. The two diagonal entries become 4 and 6.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` f64 ``) = `` {"shape":[2,2],"values":["2","0","0","3"]} ``
- `` input-b `` (`` f64 ``) = `` {"shape":[2,2],"values":["1","0","0","1"]} ``
- `` input-c `` (`` f64 ``) = `` {"shape":[2,2],"values":["0","0","0","0"]} ``
- `` input-alpha `` (`` f64 ``) = `` 1 ``
- `` input-beta `` (`` f64 ``) = `` 0 ``
- `` input-operation `` (`` i32 ``) = `` 0 ``
- `` input-matrix_c_type `` (`` i32 ``) = `` 3 ``

## What to check

- `` result `` (`` array<f64,rank=2> ``) = `` {"elements":[4,0,0,6],"shape":[2,2]} ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.blas.syr2k.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.blas.syr2k ``
