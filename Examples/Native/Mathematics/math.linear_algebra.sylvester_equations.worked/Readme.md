# Sylvester Eqs

[Open the diagram](sylvester_equations.frog)

Solve A X + X B = C for two diagonal matrices A and B. Each result equals one divided by the sum of its row and column eigenvalues.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` f64 ``) = `` {"shape":[2,2],"values":["1","0","0","2"]} ``
- `` input-b `` (`` f64 ``) = `` {"shape":[2,2],"values":["3","0","0","4"]} ``
- `` input-c `` (`` f64 ``) = `` {"shape":[2,2],"values":["1","1","1","1"]} ``

## What to check

- `` result `` (`` array<f64,rank=2> ``) = `` {"elements":[0.25,0.2,0.2,0.16666666666666666],"shape":[2,2]} ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.sylvester_equations.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.sylvester_equations ``
