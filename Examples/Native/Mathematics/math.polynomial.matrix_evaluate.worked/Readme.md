# Evaluate Polynomial with Matrix

[Open the diagram](matrix_evaluate.frog)

With p = [2, -3, 1], a = 2 x 3 array, Run displays error = -9601.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-p `` (`` f64 ``) = `` {"shape":[3],"values":["2","-3","1"]} ``
- `` input-a `` (`` f64 ``) = `` {"shape":[2,3],"values":["1","2","3","4","5","6"]} ``

## What to check

- `` error `` (`` i32 ``) = `` -9601 ``  
  Exact match

## Reference

- Example `` math.polynomial.matrix_evaluate.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.polynomial.matrix_evaluate ``
