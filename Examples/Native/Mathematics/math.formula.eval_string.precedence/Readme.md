# Evaluate an arithmetic formula

[Open the diagram](main.frog)

Expression precedence is explicit: 2 + 3 * 4 = 14. This actual compiled Formula service has no free variable.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-formula `` (`` string ``) = `` "2+3*4" ``

## What to check

- `` output-result `` (`` f64 ``) = `` 14 ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` output-error `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"status":false,"code":0,"source":""} ``  
  Exact match

## Reference

- Example `` math.formula.eval_string.precedence ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.formula.eval_string ``
