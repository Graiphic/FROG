# Generalized Eigenvalues and Vectors

[Open the diagram](generalized_eigenvalues_vectors.frog)

Solve A v = lambda B v for one-dimensional A = 6 and B = 2. The generalized eigenvalue is 3.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` f64 ``) = `` {"shape":[1,1],"values":["6"]} ``
- `` input-b `` (`` f64 ``) = `` {"shape":[1,1],"values":["2"]} ``

## What to check

- `` eigenvalues `` (`` array<c64> ``) = `` [{"imaginary":0,"real":3}] ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.generalized_eigenvalues_vectors.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.generalized_eigenvalues_vectors ``
