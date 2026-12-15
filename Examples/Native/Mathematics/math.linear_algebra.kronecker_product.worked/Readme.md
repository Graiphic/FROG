# Kronecker Prod

[Open the diagram](kronecker_product.frog)

With a = 1 x 2 array, b = 2 x 1 array, Run displays result = 2 x 2 array.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` f64 ``) = `` {"shape":[1,2],"values":["1","2"]} ``
- `` input-b `` (`` f64 ``) = `` {"shape":[2,1],"values":["3","4"]} ``

## What to check

- `` result `` (`` array<f64,rank=2> ``) = `` {"elements":[3,6,4,8],"shape":[2,2]} ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.kronecker_product.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.kronecker_product ``
