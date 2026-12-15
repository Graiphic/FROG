# Bind three named formula variables

[Open the diagram](main.frog)

variables and x_values have a one-to-one relation. 2*a-b+c^2 with a=4,b=3,c=2 equals 9.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-formula `` (`` string ``) = `` "2*a-b+c^2" ``
- `` input-variables `` (`` string ``) = `` {"shape":[3],"values":["a","b","c"]} ``
- `` input-x_values `` (`` f64 ``) = `` {"shape":[3],"values":["4","3","2"]} ``

## What to check

- `` output-result `` (`` f64 ``) = `` 9 ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` output-error `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"status":false,"code":0,"source":""} ``  
  Exact match

## Reference

- Example `` math.formula.multi_scalar.named-variables ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.formula.multi_scalar ``
