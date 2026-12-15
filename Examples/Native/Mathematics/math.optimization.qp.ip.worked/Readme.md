# Minimize a quadratic by interior points

[Open the diagram](minimiser-un-cout-quadratique-par-points-interieurs.frog)

Complete the square in x² − 4x and compare the minimum with the solver output.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-start `` (`` f64 ``) = `` {"shape":[1],"values":["1.0"]} ``

## What to check

- `` Minimum `` [`` minimum ``] (`` array<f64> ``) = `` [2] ``  
  Absolute tolerance 1e-06, relative tolerance 1e-06
- `` error out `` [`` error_out ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match

## Reference

- Example `` math.optimization.qp.ip.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.optimization.qp.ip ``
