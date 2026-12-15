# Euler Method

[Open the diagram](euler.frog)

Integrate dx/dt = 2 from x(0) = 1. Two explicit Euler steps of 0.5 s give x = 1, 2, 3. The rows of X Values correspond in order to the three Times.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-variables `` (`` string ``) = `` {"shape":[1],"values":["x"]} ``
- `` input-time_start `` (`` f64 ``) = `` 0 ``
- `` input-time_end `` (`` f64 ``) = `` 1 ``
- `` input-step `` (`` f64 ``) = `` 0.5 ``
- `` input-initial_values `` (`` f64 ``) = `` {"shape":[1],"values":["1"]} ``
- `` input-time `` (`` string ``) = `` "t" ``
- `` input-equations `` (`` string ``) = `` {"shape":[1],"values":["2"]} ``

## What to check

- `` times `` (`` array<f64> ``) = `` [0,0.5,1] ``  
  Exact match
- `` values `` (`` array<f64,rank=2> ``) = `` {"elements":[1,2,3],"shape":[3,1]} ``  
  Exact match

## Reference

- Example `` math.ode.euler.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.ode.euler ``
