# Roots Classification

[Open the diagram](classify_roots.frog)

Classify five roots into real roots, conjugate pairs and unpaired complex roots.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-roots `` (`` c64 ``) = `` {"shape":[5],"values":["-2.0+0.0i","3.0+0.0i","1.0+2.0i","1.0-2.0i","0.0+4.0i"]} ``

## What to check

- `` real_roots `` (`` array<f64> ``) = `` [-2,3] ``  
  Absolute tolerance 0, relative tolerance 0
- `` paired_roots `` (`` array<c64> ``) = `` [{"imaginary":2.0,"real":1.0},{"imaginary":-2.0,"real":1.0}] ``  
  Absolute tolerance 0, relative tolerance 0
- `` unpaired_roots `` (`` array<c64> ``) = `` [{"imaginary":4.0,"real":0.0}] ``  
  Absolute tolerance 0, relative tolerance 0

## Reference

- Example `` math.polynomial.classify_roots.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.polynomial.classify_roots ``
