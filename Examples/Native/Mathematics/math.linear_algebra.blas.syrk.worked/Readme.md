# syrk

[Open the diagram](syrk.frog)

Multiply a diagonal matrix by its transpose. Its diagonal entries 2 and 3 produce 4 and 9.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` f64 ``) = `` {"shape":[2,2],"values":["2","0","0","3"]} ``
- `` input-c `` (`` f64 ``) = `` {"shape":[2,2],"values":["0","0","0","0"]} ``
- `` input-alpha `` (`` f64 ``) = `` 1 ``
- `` input-beta `` (`` f64 ``) = `` 0 ``
- `` input-operation_a `` (`` i32 ``) = `` 0 ``
- `` input-matrix_c_type `` (`` i32 ``) = `` 3 ``

## What to check

- `` result `` (`` array<f64,rank=2> ``) = `` {"elements":[4,0,0,9],"shape":[2,2]} ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.blas.syrk.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.blas.syrk ``
