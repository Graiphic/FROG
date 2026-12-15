# Evaluate assignments with ordered outputs

[Open the diagram](main.frog)

Input names [x,z,q] bind [3,4,5]. The requested output order [p,y] yields [25,10], independently of assignment order.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-formula `` (`` string ``) = `` "y=2*x+z; p=q^2;" ``
- `` input-input_variables `` (`` string ``) = `` {"shape":[3],"values":["x","z","q"]} ``
- `` input-input_values `` (`` f64 ``) = `` {"shape":[3],"values":["3","4","5"]} ``
- `` input-output_variables `` (`` string ``) = `` {"shape":[2],"values":["p","y"]} ``

## What to check

- `` output-output_values `` (`` array<f64> ``) = `` [25,10] ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` output-error `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"status":false,"code":0,"source":""} ``  
  Exact match

## Reference

- Example `` math.formula.node.ordered-outputs ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.formula.node ``
