# Locate the minimum of a parabola

[Open the diagram](localiser-le-creux-d-une-parabole.frog)

Set the squared term to zero. Compare the minimizing point with its cost.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-accuracy `` (`` f64 ``) = `` 1e-06 ``
- `` input-formula `` (`` string ``) = `` "(x-2)^2" ``
- `` input-start `` (`` f64 ``) = `` 0 ``
- `` input-end `` (`` f64 ``) = `` 4 ``

## What to check

- `` minima `` (`` array<f64> ``) = `` [2] ``  
  Exact match
- `` costs `` (`` array<f64> ``) = `` [0] ``  
  Exact match

## Reference

- Example `` math.optimization.minima_1d.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.optimization.minima_1d ``
