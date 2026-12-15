# Adaptive coordinates preserve a straight line

[Open the diagram](main.frog)

For [2*t,t+1], every intermediate point lies exactly on the chord. The FROG refinement rule keeps the initial three parameter points and both endpoint occurrences.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-formulas `` (`` string ``) = `` {"shape":[2],"values":["2*t","t+1"]} ``
- `` input-start `` (`` f64 ``) = `` 0 ``
- `` input-end `` (`` f64 ``) = `` 2 ``
- `` input-points `` (`` u32 ``) = `` 3 ``
- `` input-epsilon `` (`` f64 ``) = `` 0.001 ``

## What to check

- `` output-x_values `` (`` array<f64> ``) = `` [0,2,4] ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` output-y_values `` (`` array<f64> ``) = `` [1,2,3] ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` output-error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.formula.xy_optimal.affine-no-refinement ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.formula.xy_optimal ``
