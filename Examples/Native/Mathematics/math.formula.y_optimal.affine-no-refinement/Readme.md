# Adaptive sampling keeps an exact straight line

[Open the diagram](main.frog)

The explicit FROG refinement rule needs no extra point on 2*x+1. Initial parameter points [0,1,2] remain ordered. This example does not claim the same adaptive grid as NI.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-formula `` (`` string ``) = `` "2*x+1" ``
- `` input-start `` (`` f64 ``) = `` 0 ``
- `` input-end `` (`` f64 ``) = `` 2 ``
- `` input-points `` (`` u32 ``) = `` 3 ``
- `` input-epsilon `` (`` f64 ``) = `` 0.001 ``

## What to check

- `` output-x_values `` (`` array<f64> ``) = `` [0,1,2] ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` output-y_values `` (`` array<f64> ``) = `` [1,3,5] ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` output-error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.formula.y_optimal.affine-no-refinement ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.formula.y_optimal ``
