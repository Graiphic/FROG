# A x B

[Open the diagram](matrix_multiply.frog)

With a = 2 x 2 array, b = 2 x 2 array, Run displays result = 2 x 2 array.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` f64 ``) = `` {"shape":[2,2],"values":["1","2","3","4"]} ``
- `` input-b `` (`` f64 ``) = `` {"shape":[2,2],"values":["2","0","0","3"]} ``

## What to check

- `` result `` (`` array<f64,rank=2> ``) = `` {"elements":[2,6,6,12],"shape":[2,2]} ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.matrix_multiply.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.matrix_multiply ``
