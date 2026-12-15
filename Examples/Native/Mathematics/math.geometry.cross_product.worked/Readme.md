# Cross Product

[Open the diagram](cross_product.frog)

With a = [1, 0, 0], b = [0, 1, 0], Run displays cross = [0, 0, 1], error = 0.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` f64 ``) = `` {"shape":[3],"values":["1","0","0"]} ``
- `` input-b `` (`` f64 ``) = `` {"shape":[3],"values":["0","1","0"]} ``

## What to check

- `` cross `` (`` array<f64> ``) = `` [0,0,1] ``  
  Exact match
- `` error `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` math.geometry.cross_product.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.geometry.cross_product ``
