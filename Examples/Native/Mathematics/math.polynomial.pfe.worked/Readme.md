# PFE

[Open the diagram](pfe.frog)

Expand (3+2x)/(2+3x+x²) into partial fractions. Inspect its real poles at -2 and -1 and their multiplicities.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-numerator `` (`` f64 ``) = `` {"shape":[2],"values":["3","2"]} ``
- `` input-denominator `` (`` f64 ``) = `` {"shape":[3],"values":["2","3","1"]} ``

## What to check

- `` poles `` (`` array<c64> ``) = `` [{"imaginary":0.0,"real":-2.0},{"imaginary":0.0,"real":-1.0}] ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` multiplicity `` (`` array<i32> ``) = `` [1,1] ``  
  Absolute tolerance 0, relative tolerance 0

## Reference

- Example `` math.polynomial.pfe.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.polynomial.pfe ``
