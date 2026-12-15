# gemm

[Open the diagram](gemm.frog)

With a = 2 x 2 array, b = 2 x 2 array, c = 2 x 2 array, alpha = 1, beta = 0, Run displays result = 2 x 2 array.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` f64 ``) = `` {"shape":[2,2],"values":["1","2","3","4"]} ``
- `` input-b `` (`` f64 ``) = `` {"shape":[2,2],"values":["2","0","0","3"]} ``
- `` input-c `` (`` f64 ``) = `` {"shape":[2,2],"values":["0","0","0","0"]} ``
- `` input-alpha `` (`` f64 ``) = `` 1 ``
- `` input-beta `` (`` f64 ``) = `` 0 ``

## What to check

- `` result `` (`` array<f64,rank=2> ``) = `` {"elements":[2,6,6,12],"shape":[2,2]} ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.blas.gemm.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.blas.gemm ``
