# Create Interpolating Polynomial

[Open the diagram](create_interpolating_polynomial.frog)

Build a one-piece polynomial representation on [0,2] with coefficients [2,3]. Read back the breakpoints and the full coefficient matrix.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x_locations `` (`` f64 ``) = `` {"shape":[2],"values":["0","2"]} ``
- `` input-coefficients `` (`` f64 ``) = `` {"shape":[1,2],"values":["2","3"]} ``

## What to check

- `` piecewise_polynomial `` (`` cluster<"x_locations":array<f64>,"coefficients":array<f64,rank=2>> ``) = `` {"coefficients":{"elements":[2,3],"shape":[1,2]},"x_locations":[0,2]} ``  
  Absolute tolerance 0, relative tolerance 0

## Reference

- Example `` math.interpolation.create_interpolating_polynomial.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.interpolation.create_interpolating_polynomial ``
