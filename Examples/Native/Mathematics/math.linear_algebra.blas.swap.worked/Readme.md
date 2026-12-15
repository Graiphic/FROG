# swap

[Open the diagram](swap.frog)

With x = [2, 3], y = [4, 5], Run displays x_out = [4, 5], y_out = [2, 3].

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[2],"values":["2","3"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[2],"values":["4","5"]} ``

## What to check

- `` x_out `` (`` array<f64> ``) = `` [4,5] ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12
- `` y_out `` (`` array<f64> ``) = `` [2,3] ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.blas.swap.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.blas.swap ``
