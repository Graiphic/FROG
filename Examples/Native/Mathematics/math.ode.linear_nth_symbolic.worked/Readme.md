# Solve an exponential decay symbolically

[Open the diagram](trouver-l-expression-d-une-decroissance-exponentielle.frog)

Inspect the expression for a decay starting at 1.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-coefficients `` (`` f64 ``) = `` {"shape":[1],"values":["1"]} ``
- `` input-initial_values `` (`` f64 ``) = `` {"shape":[1],"values":["1"]} ``

## What to check

- `` Solution `` [`` formula ``] (`` string ``) = `` "(1)*exp((-1)*t)" ``  
  Exact match
- `` Diagnostic code `` [`` error ``] (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.ode.linear_nth_symbolic.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.ode.linear_nth_symbolic ``
