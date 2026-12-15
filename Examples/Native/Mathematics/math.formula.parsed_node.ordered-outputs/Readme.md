# Evaluate a persisted prepared assignment program

[Open the diagram](main.frog)

The real authoring producer stores named inputs [x,z,q] and outputs [p,y] with its AST. Values [3,4,5] produce [25,10] without reparsing the original source text at execution.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-input_values `` (`` f64 ``) = `` {"shape":[3],"values":["3","4","5"]} ``

## What to check

- `` output-output_values `` (`` array<f64> ``) = `` [25,10] ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` output-error `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"status":false,"code":0,"source":""} ``  
  Exact match

## Reference

- Example `` math.formula.parsed_node.ordered-outputs ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.formula.parsed_node ``
