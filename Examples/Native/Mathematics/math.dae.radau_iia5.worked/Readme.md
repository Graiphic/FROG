# Solve an implicit equation with Radau

[Open the diagram](resoudre-une-equation-implicite-avec-radau.frog)

Use the residual dx + x with x(0) = 1 and an initial derivative of −1.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-initial_values `` (`` f64 ``) = `` {"shape":[1],"values":["1"]} ``
- `` input-initial_derivatives `` (`` f64 ``) = `` {"shape":[1],"values":["-1"]} ``

## What to check

- `` error out `` [`` error_out ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match
- `` Last time `` [`` max ``] (`` f64 ``) = `` 1.0 ``  
  Exact match

## Reference

- Example `` math.dae.radau_iia5.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.dae.radau_iia5 ``, `` array.max_min ``
