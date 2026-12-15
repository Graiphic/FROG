# RK 4th Order

[Open the diagram](rk4.frog)

Integrate dx/dt = t from x(0) = 0 using two RK4 steps. Read x(t) = t²/2 at 0, 0.5 and 1.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-variables `` (`` string ``) = `` {"shape":[1],"values":["x"]} ``
- `` input-time_start `` (`` f64 ``) = `` 0 ``
- `` input-time_end `` (`` f64 ``) = `` 1 ``
- `` input-step `` (`` f64 ``) = `` 0.5 ``
- `` input-initial_values `` (`` f64 ``) = `` {"shape":[1],"values":["0"]} ``
- `` input-time `` (`` string ``) = `` "t" ``
- `` input-equations `` (`` string ``) = `` {"shape":[1],"values":["t"]} ``

## What to check

- `` times `` (`` array<f64> ``) = `` [0,0.5,1] ``  
  Exact match
- `` values `` (`` array<f64,rank=2> ``) = `` {"elements":[0,0.125,0.5],"shape":[3,1]} ``  
  Absolute tolerance 1.8e-15, relative tolerance 0

## Reference

- Example `` math.ode.rk4.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.ode.rk4 ``
