# CK 5th Order

[Open the diagram](cash_karp54.frog)

Integrate dx/dt = 2 using a single Cash–Karp step from 0 to 1. The exact solution from x(0) = 1 ends at 3.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-variables `` (`` string ``) = `` {"shape":[1],"values":["x"]} ``
- `` input-time_start `` (`` f64 ``) = `` 0 ``
- `` input-time_end `` (`` f64 ``) = `` 1 ``
- `` input-step `` (`` f64 ``) = `` 1 ``
- `` input-initial_values `` (`` f64 ``) = `` {"shape":[1],"values":["1"]} ``
- `` input-time `` (`` string ``) = `` "t" ``
- `` input-equations `` (`` string ``) = `` {"shape":[1],"values":["2"]} ``
- `` input-accuracy `` (`` f64 ``) = `` 1e-08 ``

## What to check

- `` times `` (`` array<f64> ``) = `` [0,1] ``  
  Exact match
- `` values `` (`` array<f64,rank=2> ``) = `` {"elements":[1,3],"shape":[2,1]} ``  
  Exact match

## Reference

- Example `` math.ode.cash_karp54.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.ode.cash_karp54 ``
