# Test Matrix Type

[Open the diagram](test_matrix_type.frog)

Test whether the diagonal matrix diag(1,0) is positive semidefinite. The result is true despite its zero eigenvalue.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` f64 ``) = `` {"shape":[2,2],"values":["1","0","0","0"]} ``
- `` input-matrix_type `` (`` i32 ``) = `` 6 ``

## What to check

- `` result `` (`` bool ``) = `` true ``  
  Exact match

## Reference

- Example `` math.linear_algebra.test_matrix_type.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.test_matrix_type ``
