# Inverse Matrix

[Open the diagram](inverse_matrix.frog)

Multiply the inverse by A to check for the identity matrix.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` f64 ``) = `` {"shape":[2,2],"values":["4","7","2","6"]} ``

## What to check

- `` result `` (`` array<f64,rank=2> ``) = `` {"elements":[0.6,-0.7,-0.2,0.4],"shape":[2,2]} ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.inverse_matrix.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.inverse_matrix ``
