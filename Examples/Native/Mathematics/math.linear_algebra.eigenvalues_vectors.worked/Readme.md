# Eigenvalues and Vectors

[Open the diagram](eigenvalues_vectors.frog)

For the one-by-one matrix [3] the unique eigenvalue is 3. Inspect the complex-valued eigenvalue array.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` f64 ``) = `` {"shape":[1,1],"values":["3"]} ``

## What to check

- `` eigenvalues `` (`` array<c64> ``) = `` [{"imaginary":0,"real":3}] ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.eigenvalues_vectors.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.eigenvalues_vectors ``
