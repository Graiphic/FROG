# Poly Fit Coef

[Open the diagram](polynomial_fit_coefficients.frog)

With x = [0, 1, 2, ...] (6 elements), y = [1, 6, 17, ...] (6 elements), polynomial_order = 2, Run displays coefficients = [1, 2, 3].

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[6],"values":["0","1","2","3","4","5"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[6],"values":["1","6","17","34","57","86"]} ``
- `` input-polynomial_order `` (`` i32 ``) = `` 2 ``

## What to check

- `` coefficients `` (`` array<f64> ``) = `` [1,2,3] ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10

## Reference

- Example `` math.fitting.polynomial_fit_coefficients.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.fitting.polynomial_fit_coefficients ``
