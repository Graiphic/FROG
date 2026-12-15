# Create Real Matrix From Eigenvalues

[Open the diagram](real_matrix_from_eigenvalues.frog)

Construct the real companion matrix for roots 2 and 3. Its characteristic polynomial is t squared minus 5t plus 6. The last row is [-6,5].

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-eigenvalues `` (`` c64 ``) = `` {"shape":[2],"values":["2+0i","3+0i"]} ``

## What to check

- `` result `` (`` array<f64,rank=2> ``) = `` {"elements":[0,1,-6,5],"shape":[2,2]} ``  
  Absolute tolerance 0, relative tolerance 0

## Reference

- Example `` math.linear_algebra.real_matrix_from_eigenvalues.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.real_matrix_from_eigenvalues ``
