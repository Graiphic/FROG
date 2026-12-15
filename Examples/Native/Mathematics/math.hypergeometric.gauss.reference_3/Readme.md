# Gauss — reference 3

[Open the diagram](main.frog)

Evaluates ordinary Gauss hypergeometric 2F1, not a Gaussian density or regularized 2F1/Gamma(c).

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` 0.5 ``
- `` input-a `` (`` f64 ``) = `` 1 ``
- `` input-b `` (`` f64 ``) = `` 1 ``
- `` input-c `` (`` f64 ``) = `` 2 ``

## What to check

- `` output-value `` (`` f64 ``) = `` 1.386294361119890618834464242916353136151000268720510508 ``  
  Absolute tolerance 2e-11, relative tolerance 2e-11

## Reference

- Example `` math.hypergeometric.gauss.reference_3 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.hypergeometric.gauss ``
