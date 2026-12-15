# Matrix Log

[Open the diagram](matrix_log.frog)

The principal matrix logarithm of the identity is the zero matrix.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` f64 ``) = `` {"shape":[2,2],"values":["1","0","0","1"]} ``
- `` input-logarithm_option `` (`` u16 ``) = `` 0 ``

## What to check

- `` result `` (`` array<c64,rank=2> ``) = `` {"elements":[{"imaginary":0,"real":0},{"imaginary":0,"real":0},{"imaginary":0,"real":0},{"imaginary":0,"real":0}],"shape":[2,2]} ``  
  Exact match

## Reference

- Example `` math.linear_algebra.matrix_log.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.matrix_log ``
