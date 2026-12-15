# SVD

[Open the diagram](svd.frog)

With a = 2 x 2 array, Run displays singular_values = [3, 2].

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` f64 ``) = `` {"shape":[2,2],"values":["2","0","0","3"]} ``

## What to check

- `` singular_values `` (`` array<f64> ``) = `` [3,2] ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.svd.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.svd ``
