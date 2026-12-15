# Evaluate named variables over three columns

[Open the diagram](main.frog)

The FROG profile stores one row per variable and one column per point. 10*a+b over rows [1,2,3] and [4,5,6] gives [14,25,36].

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-formula `` (`` string ``) = `` "10*a+b" ``
- `` input-variables `` (`` string ``) = `` {"shape":[2],"values":["a","b"]} ``
- `` input-x_values `` (`` f64 ``) = `` {"shape":[2,3],"values":["1","2","3","4","5","6"]} ``

## What to check

- `` output-y_values `` (`` array<f64> ``) = `` [14,25,36] ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` output-error `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"status":false,"code":0,"source":""} ``  
  Exact match

## Reference

- Example `` math.formula.multi_array.variables-by-points ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.formula.multi_array ``
