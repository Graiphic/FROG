# Gen. Linear Fit

[Open the diagram](general_linear_fit.frog)

Fit intercept and slope using the two columns of the design matrix for y = 1 + 2x. The coefficient vector is [1,2].

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-h `` (`` f64 ``) = `` {"shape":[6,2],"values":["1","1","1","2","1","3","1","4","1","5","1","6"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[6],"values":["3","5","7","9","11","13"]} ``

## What to check

- `` coefficients `` (`` array<f64> ``) = `` [1,2] ``  
  Absolute tolerance 1e-10, relative tolerance 1e-10

## Reference

- Example `` math.fitting.general_linear_fit.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.fitting.general_linear_fit ``
