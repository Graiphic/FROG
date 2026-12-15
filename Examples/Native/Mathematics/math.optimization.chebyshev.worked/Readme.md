# Chebyshev Approx

[Open the diagram](chebyshev.frog)

With start = -1, end = 1, order = 2, points = 3, formula = "x*x", Run displays coefficients = [0.5, 0, 0.5].

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-start `` (`` f64 ``) = `` -1 ``
- `` input-end `` (`` f64 ``) = `` 1 ``
- `` input-order `` (`` i32 ``) = `` 2 ``
- `` input-points `` (`` i32 ``) = `` 3 ``
- `` input-formula `` (`` string ``) = `` "x*x" ``

## What to check

- `` coefficients `` (`` array<f64> ``) = `` [0.5,0,0.5] ``  
  Absolute tolerance 2e-06, relative tolerance 2e-06

## Reference

- Example `` math.optimization.chebyshev.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.optimization.chebyshev ``
