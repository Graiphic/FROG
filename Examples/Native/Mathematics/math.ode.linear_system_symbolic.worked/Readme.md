# Solve two independent decays

[Open the diagram](resoudre-deux-decroissances-symboliquement.frog)

Compare the two rates of decay, 1 and 2.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-matrix `` (`` f64 ``) = `` {"shape":[2,2],"values":["-1","0","0","-2"]} ``
- `` input-initial_values `` (`` f64 ``) = `` {"shape":[2],"values":["1","1"]} ``

## What to check

- `` Solution `` [`` formula ``] (`` string ``) = `` "(1)*exp((-1)*t)\u000a(1)*exp((-2)*t)" ``  
  Exact match
- `` Diagnostic code `` [`` error ``] (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.ode.linear_system_symbolic.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.ode.linear_system_symbolic ``
