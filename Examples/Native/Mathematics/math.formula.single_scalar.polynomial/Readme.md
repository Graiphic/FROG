# Evaluate a polynomial at x=3

[Open the diagram](main.frog)

The one named variable is bound to scalar x. x^2 + 2*x + 1 at 3 equals 16. The standard Error Cluster is also observed.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-formula `` (`` string ``) = `` "x^2+2*x+1" ``
- `` input-x `` (`` f64 ``) = `` 3 ``

## What to check

- `` output-result `` (`` f64 ``) = `` 16 ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` output-error `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"status":false,"code":0,"source":""} ``  
  Exact match

## Reference

- Example `` math.formula.single_scalar.polynomial ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.formula.single_scalar ``
