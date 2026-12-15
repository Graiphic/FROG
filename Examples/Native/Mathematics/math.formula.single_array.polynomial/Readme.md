# Evaluate a formula at three points

[Open the diagram](main.frog)

A rank-one F64 Array is evaluated element by element: x^2+1 at [-2,0,3] gives [5,1,10]. No shape or point is manufactured.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-formula `` (`` string ``) = `` "x^2+1" ``
- `` input-x_values `` (`` f64 ``) = `` {"shape":[3],"values":["-2","0","3"]} ``

## What to check

- `` output-y_values `` (`` array<f64> ``) = `` [5,1,10] ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` output-error `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"status":false,"code":0,"source":""} ``  
  Exact match

## Reference

- Example `` math.formula.single_array.polynomial ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.formula.single_array ``
