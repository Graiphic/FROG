# zhemv

[Open the diagram](zhemv.frog)

Apply a Hermitian diagonal matrix to [1+i, 2]. The output is [2+2i, 6].

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` c64 ``) = `` {"shape":[2,2],"values":["2","0","0","3"]} ``
- `` input-x `` (`` c64 ``) = `` {"shape":[2],"values":["1+1i","2+0i"]} ``
- `` input-y `` (`` c64 ``) = `` {"shape":[2],"values":["0+0i","0+0i"]} ``
- `` input-matrix_a_type `` (`` i32 ``) = `` 3 ``

## What to check

- `` result `` (`` array<c64> ``) = `` {"elements":[{"imaginary":2,"real":2},{"imaginary":0,"real":6}],"shape":[2]} ``  
  Absolute tolerance 0, relative tolerance 0

## Reference

- Example `` math.linear_algebra.blas.zhemv.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.blas.zhemv ``
