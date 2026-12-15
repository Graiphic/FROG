# zdotc

[Open the diagram](zdotc.frog)

Take the conjugate inner product of 1+i with itself. The squared magnitude is 2.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` c64 ``) = `` {"shape":[1],"values":["1+1i"]} ``
- `` input-y `` (`` c64 ``) = `` {"shape":[1],"values":["1+1i"]} ``
- `` input-x_inc `` (`` i32 ``) = `` 1 ``
- `` input-y_inc `` (`` i32 ``) = `` 1 ``

## What to check

- `` result `` (`` c64 ``) = `` {"imaginary":0,"real":2} ``  
  Exact match

## Reference

- Example `` math.linear_algebra.blas.zdotc.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.blas.zdotc ``
