# Build a matrix from two columns

[Open the diagram](build.frog)

Combine [2, 4, 6] with [1, 3, 5]. The middle row should be [4, 3].

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-element1 `` (`` f64 ``) = `` {"shape":[3],"values":["2","4","6"]} ``
- `` input-element2 `` (`` f64 ``) = `` {"shape":[3],"values":["1","3","5"]} ``

## What to check

- `` result `` (`` array<f64,rank=2> ``) = `` {"elements":[2,1,4,3,6,5],"shape":[3,2]} ``  
  Exact match

## Reference

- Example `` array.matrix.build.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` array.matrix.build ``
