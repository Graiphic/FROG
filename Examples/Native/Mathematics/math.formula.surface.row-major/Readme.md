# Sample a two-variable surface

[Open the diagram](main.frog)

For 100*x1+x2, rows follow x2 and columns follow x1 in the explicit FROG v1 layout. The output is a rank-two Array, distinct from a Matrix.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-formula `` (`` string ``) = `` "100*x1+x2" ``
- `` input-start `` (`` f64 ``) = `` {"shape":[2],"values":["0","10"]} ``
- `` input-end `` (`` f64 ``) = `` {"shape":[2],"values":["2","30"]} ``
- `` input-points `` (`` u32 ``) = `` 3 ``

## What to check

- `` output-x1_values `` (`` array<f64> ``) = `` [0,1,2] ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` output-x2_values `` (`` array<f64> ``) = `` [10,20,30] ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` output-y_values `` (`` array<f64,rank=2> ``) = `` {"shape":[3,3],"elements":[10,110,210,20,120,220,30,130,230]} ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` output-error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.formula.surface.row-major ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.formula.surface ``
