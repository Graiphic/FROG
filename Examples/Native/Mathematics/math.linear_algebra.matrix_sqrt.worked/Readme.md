# Matrix Sqrt

[Open the diagram](matrix_sqrt.frog)

Take the principal square root of a positive diagonal matrix with diagonal 4 and 9. The diagonal of the result is 2 and 3.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` f64 ``) = `` {"shape":[2,2],"values":["4","0","0","9"]} ``

## What to check

- `` result `` (`` array<c64,rank=2> ``) = `` {"elements":[{"imaginary":0,"real":2},{"imaginary":0,"real":0},{"imaginary":0,"real":0},{"imaginary":0,"real":3}],"shape":[2,2]} ``  
  Exact match

## Reference

- Example `` math.linear_algebra.matrix_sqrt.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.matrix_sqrt ``
