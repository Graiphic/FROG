# Evaluate a persisted prepared expression

[Open the diagram](main.frog)

The real authoring producer stores the versioned FROG AST of x^2+c. Binding [c,x] to [4,5] yields 29. This portable Record is not an NI binary instruction table.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-variables `` (`` string ``) = `` {"shape":[2],"values":["c","x"]} ``
- `` input-x_values `` (`` f64 ``) = `` {"shape":[2],"values":["4","5"]} ``

## What to check

- `` output-result `` (`` f64 ``) = `` 29 ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` output-error `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"status":false,"code":0,"source":""} ``  
  Exact match

## Reference

- Example `` math.formula.parsed_string.reordered-bindings ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.formula.parsed_string ``
