# Evaluate Interpolating Polynomial

[Open the diagram](evaluate_interpolating_polynomial.frog)

Evaluate the interval polynomial 2 + 3x on [0,2]. Coefficients are stored in increasing power. Its values at 0, 1 and 2 are 2, 5 and 8.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-xi `` (`` f64 ``) = `` {"shape":[3],"values":["0","1","2"]} ``

## What to check

- `` yi `` (`` array<f64> ``) = `` [2,5,8] ``  
  Absolute tolerance 0, relative tolerance 0

## Reference

- Example `` math.interpolation.evaluate_interpolating_polynomial.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.interpolation.evaluate_interpolating_polynomial ``
