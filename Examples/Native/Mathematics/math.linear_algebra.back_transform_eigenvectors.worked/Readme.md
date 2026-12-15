# Back Transform Eigenvectors

[Open the diagram](back_transform_eigenvectors.frog)

Apply back-transformation to unit eigenvectors with unity scale. With no balancing change the eigenvector matrix stays the identity.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-eigenvectors `` (`` f64 ``) = `` {"shape":[2,2],"values":["1","0","0","1"]} ``
- `` input-scale `` (`` f64 ``) = `` {"shape":[2],"values":["1","1"]} ``
- `` input-index_low `` (`` i32 ``) = `` 0 ``
- `` input-index_high `` (`` i32 ``) = `` 1 ``

## What to check

- `` result `` (`` array<f64,rank=2> ``) = `` {"elements":[1,0,0,1],"shape":[2,2]} ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.back_transform_eigenvectors.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.back_transform_eigenvectors ``
