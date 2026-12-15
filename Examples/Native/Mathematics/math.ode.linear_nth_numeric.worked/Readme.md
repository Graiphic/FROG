# Linear nth Order Numeric

[Open the diagram](linear_nth_numeric.frog)

Solve x″ = 0 from x(0) = 1 and x′(0) = 2. Three samples of the line x(t) = 1 + 2t show how the coefficients and initial derivatives are ordered.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-coefficients `` (`` f64 ``) = `` {"shape":[2],"values":["0","0"]} ``
- `` input-initial_values `` (`` f64 ``) = `` {"shape":[2],"values":["1","2"]} ``
- `` input-points `` (`` u32 ``) = `` 3 ``
- `` input-time_start `` (`` f64 ``) = `` 0 ``
- `` input-time_end `` (`` f64 ``) = `` 1 ``

## What to check

- `` times `` (`` array<f64> ``) = `` [0,0.5,1] ``  
  Exact match
- `` values `` (`` array<f64> ``) = `` [1,2,3] ``  
  Exact match

## Reference

- Example `` math.ode.linear_nth_numeric.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.ode.linear_nth_numeric ``
