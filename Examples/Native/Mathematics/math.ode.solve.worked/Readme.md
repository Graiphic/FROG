# Sample a decay with Runge–Kutta

[Open the diagram](echantillonner-une-decroissance-avec-rungekutta.frog)

Compare one second of simulated decay with exp(−t).

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-initial_values `` (`` f64 ``) = `` {"shape":[1],"values":["1"]} ``

## What to check

- `` error out `` [`` error_out ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match
- `` Last time `` [`` max ``] (`` f64 ``) = `` 1.0 ``  
  Exact match

## Reference

- Example `` math.ode.solve.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.ode.solve ``, `` array.max_min ``
