# LP

[Open the diagram](lp.frog)

With c = [3, 2], m = 3 x 2 array, b = [-4, -2, -3], Run displays maximum = 10, solution = [2, 2].

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-c `` (`` f64 ``) = `` {"shape":[2],"values":["3","2"]} ``
- `` input-m `` (`` f64 ``) = `` {"shape":[3,2],"values":["-1","-1","-1","0","0","-1"]} ``
- `` input-b `` (`` f64 ``) = `` {"shape":[3],"values":["-4","-2","-3"]} ``

## What to check

- `` maximum `` (`` f64 ``) = `` 10 ``  
  Absolute tolerance 2e-06, relative tolerance 2e-06
- `` solution `` (`` array<f64> ``) = `` [2,2] ``  
  Absolute tolerance 2e-06, relative tolerance 2e-06

## Reference

- Example `` math.optimization.lp.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.optimization.lp ``
