# zdotu

[Open the diagram](zdotu.frog)

Multiply 1+i by itself without conjugation. The result is 2i.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` c64 ``) = `` {"shape":[1],"values":["1+1i"]} ``
- `` input-y `` (`` c64 ``) = `` {"shape":[1],"values":["1+1i"]} ``
- `` input-x_inc `` (`` i32 ``) = `` 1 ``
- `` input-y_inc `` (`` i32 ``) = `` 1 ``

## What to check

- `` result `` (`` c64 ``) = `` {"imaginary":2,"real":0} ``  
  Exact match

## Reference

- Example `` math.linear_algebra.blas.zdotu.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.blas.zdotu ``
