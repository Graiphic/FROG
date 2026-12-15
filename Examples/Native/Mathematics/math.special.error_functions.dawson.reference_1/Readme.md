# Dawson — reference 1

[Open the diagram](main.frog)

Evaluates Dawson D(q)=exp(-q*q)*integral(0,q,exp(t*t),dt) with a dedicated stable algorithm.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` -2 ``

## What to check

- `` output-result `` (`` f64 ``) = `` 0.30134038892379195 ``  
  Absolute tolerance 2e-13, relative tolerance 2e-13

## Reference

- Example `` math.special.error_functions.dawson.reference_1 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.special.error_functions.dawson ``
