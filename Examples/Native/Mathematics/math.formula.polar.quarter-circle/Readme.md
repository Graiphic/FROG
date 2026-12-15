# Sample a polar quarter circle

[Open the diagram](main.frog)

Radius 2 over angles [0,pi/4,pi/2] gives x=[2,sqrt(2),0],y=[0,sqrt(2),2]. The oracle uses analytic constants with absolute/relative tolerance 1e-12.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-formula `` (`` string ``) = `` "2" ``
- `` input-start `` (`` f64 ``) = `` 0 ``
- `` input-end `` (`` f64 ``) = `` 1.5707963267948966 ``
- `` input-points `` (`` u32 ``) = `` 3 ``

## What to check

- `` output-x_values `` (`` array<f64> ``) = `` [2,1.4142135623730951,0] ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` output-y_values `` (`` array<f64> ``) = `` [0,1.4142135623730951,2] ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` output-error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.formula.polar.quarter-circle ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.formula.polar ``
