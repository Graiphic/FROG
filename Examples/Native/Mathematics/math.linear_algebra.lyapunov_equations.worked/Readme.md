# Lyapunov Eqs

[Open the diagram](lyapunov_equations.frog)

Solve the continuous Lyapunov equation for the stable diagonal system with rates -1 and -2. The solution diagonal is one half and one quarter.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` f64 ``) = `` {"shape":[2,2],"values":["-1","0","0","-2"]} ``
- `` input-b `` (`` f64 ``) = `` {"shape":[2,2],"values":["-1","0","0","-1"]} ``

## What to check

- `` result `` (`` array<f64,rank=2> ``) = `` {"elements":[0.5,0,0,0.25],"shape":[2,2]} ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.lyapunov_equations.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.lyapunov_equations ``
