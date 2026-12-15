# Generalized SVD

[Open the diagram](generalized_svd.frog)

Find the generalized singular value of the one-by-one matrix pair A = 3 and B = 4. Their singular-value ratio is 0.75.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` f64 ``) = `` {"shape":[1,1],"values":["3"]} ``
- `` input-b `` (`` f64 ``) = `` {"shape":[1,1],"values":["4"]} ``
- `` input-values_only `` (`` bool ``) = `` true ``

## What to check

- `` singular_values `` (`` array<f64> ``) = `` [0.75] ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.generalized_svd.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.generalized_svd ``
