# Erf — reference 2

[Open the diagram](main.frog)

Evaluates erf(q)=2/sqrt(pi)*integral(0,q,exp(-t*t),dt).

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` -1 ``

## What to check

- `` output-result `` (`` f64 ``) = `` 0.8427007929497149 ``  
  Absolute tolerance 2e-13, relative tolerance 2e-13

## Reference

- Example `` math.special.error_functions.erf.reference_2 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.special.error_functions.erf ``
