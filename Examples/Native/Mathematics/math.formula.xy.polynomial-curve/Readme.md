# Sample two coordinates of a curve

[Open the diagram](main.frog)

The parameter t is sampled at [0,1,2]. Formulas [2*t,t^2] give the independent point pairs (0,0),(2,1),(4,4).

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-formulas `` (`` string ``) = `` {"shape":[2],"values":["2*t","t^2"]} ``
- `` input-start `` (`` f64 ``) = `` 0 ``
- `` input-end `` (`` f64 ``) = `` 2 ``
- `` input-points `` (`` u32 ``) = `` 3 ``

## What to check

- `` output-x_values `` (`` array<f64> ``) = `` [0,2,4] ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` output-y_values `` (`` array<f64> ``) = `` [0,1,4] ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` output-error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.formula.xy.polynomial-curve ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.formula.xy ``
