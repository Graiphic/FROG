# Linear System Numeric

[Open the diagram](linear_system_numeric.frog)

Integrate a two-state linear system with x′ = v, v′ = 0, x(0) = 1 and v(0) = 2. Each output row contains position and velocity at its sample time.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-matrix `` (`` f64 ``) = `` {"shape":[2,2],"values":["0","1","0","0"]} ``
- `` input-initial_values `` (`` f64 ``) = `` {"shape":[2],"values":["1","2"]} ``
- `` input-points `` (`` u32 ``) = `` 3 ``
- `` input-time_start `` (`` f64 ``) = `` 0 ``
- `` input-time_end `` (`` f64 ``) = `` 1 ``

## What to check

- `` times `` (`` array<f64> ``) = `` [0,0.5,1] ``  
  Exact match
- `` values `` (`` array<f64,rank=2> ``) = `` {"elements":[1,2,2,2,3,2],"shape":[3,2]} ``  
  Exact match

## Reference

- Example `` math.ode.linear_system_numeric.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.ode.linear_system_numeric ``
