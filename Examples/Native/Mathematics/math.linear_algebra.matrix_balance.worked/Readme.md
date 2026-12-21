# Matrix Balance

[Open the diagram](matrix_balance.frog)

Compare row and column magnitudes after balancing A.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` f64 ``) = `` {"shape":[2,2],"values":["2","0","0","3"]} ``

## What to check

- `` result `` (`` array<f64,rank=2> ``) = `` {"elements":[2,0,0,3],"shape":[2,2]} ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.matrix_balance.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.matrix_balance ``
