# CG nD

[Open the diagram](cg_nd.frog)

With start = [-4, 3], variables = ["u", "v"], formula = "(u-1)^2+4*(v+2)^2+3", Run displays minimum = [1, -2], cost = 3.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-start `` (`` f64 ``) = `` {"shape":[2],"values":["-4","3"]} ``
- `` input-variables `` (`` string ``) = `` {"shape":[2],"values":["u","v"]} ``
- `` input-formula `` (`` string ``) = `` "(u-1)^2+4*(v+2)^2+3" ``

## What to check

- `` minimum `` (`` array<f64> ``) = `` [1,-2] ``  
  Absolute tolerance 2e-06, relative tolerance 2e-06
- `` cost `` (`` f64 ``) = `` 3 ``  
  Absolute tolerance 2e-06, relative tolerance 2e-06

## Reference

- Example `` math.optimization.cg_nd.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.optimization.cg_nd ``
