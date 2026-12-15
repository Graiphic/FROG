# Poly From PFE

[Open the diagram](from_pfe.frog)

Reconstruct the rational polynomial with simple poles -2 and -1 and residues 1. Its coefficient vectors represent (3+2x)/(2+3x+x²).

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-residues `` (`` c64 ``) = `` {"shape":[2,1],"values":["1","1"]} ``
- `` input-poles `` (`` c64 ``) = `` {"shape":[2],"values":["-2+0i","-1+0i"]} ``
- `` input-multiplicity `` (`` i32 ``) = `` {"shape":[2],"values":["1","1"]} ``

## What to check

- `` numerator `` (`` array<c64> ``) = `` [{"imaginary":0,"real":3},{"imaginary":0,"real":2}] ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12
- `` denominator `` (`` array<c64> ``) = `` [{"imaginary":0,"real":2},{"imaginary":0,"real":3},{"imaginary":0,"real":1}] ``  
  Absolute tolerance 1e-12, relative tolerance 1e-12

## Reference

- Example `` math.polynomial.from_pfe.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.polynomial.from_pfe ``
