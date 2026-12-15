# Outer Product

[Open the diagram](outer_product.frog)

With x = [1, 2], y = [3, 4], Run displays result = 2 x 2 array.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[2],"values":["1","2"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[2],"values":["3","4"]} ``

## What to check

- `` result `` (`` array<f64,rank=2> ``) = `` {"elements":[3,4,6,8],"shape":[2,2]} ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.outer_product.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.outer_product ``
