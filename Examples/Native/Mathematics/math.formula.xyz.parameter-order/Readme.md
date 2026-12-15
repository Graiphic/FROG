# Sample three parametric coordinates

[Open the diagram](main.frog)

The t1 axis varies fastest in the FROG v1 flattened grid. Formulas [t1,t2,t1+2*t2] preserve the ordered coordinate triple at all four points.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-formulas `` (`` string ``) = `` {"shape":[3],"values":["t1","t2","t1+2*t2"]} ``
- `` input-start `` (`` f64 ``) = `` {"shape":[2],"values":["0","10"]} ``
- `` input-end `` (`` f64 ``) = `` {"shape":[2],"values":["1","20"]} ``
- `` input-points `` (`` u32 ``) = `` 2 ``

## What to check

- `` output-x_values `` (`` array<f64> ``) = `` [0,1,0,1] ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` output-y_values `` (`` array<f64> ``) = `` [10,10,20,20] ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` output-z_values `` (`` array<f64> ``) = `` [20,21,40,41] ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` output-error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.formula.xyz.parameter-order ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.formula.xyz ``
