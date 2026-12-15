# Transpose Matrix

[Open the diagram](transpose.frog)

With matrix = 2 x 3 array, Run displays result = 3 x 2 array.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-matrix `` (`` f64 ``) = `` {"shape":[2,3],"values":["1","2","3","4","5","6"]} ``

## What to check

- `` result `` (`` array<f64,rank=2> ``) = `` {"elements":[1,4,2,5,3,6],"shape":[3,2]} ``  
  Exact match

## Reference

- Example `` array.matrix.transpose.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` array.matrix.transpose ``
