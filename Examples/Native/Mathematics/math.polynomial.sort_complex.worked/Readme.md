# Sort Complex Numbers

[Open the diagram](sort_complex.frog)

Sort the three complex numbers by the default order and display their original zero-based indices.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-numbers `` (`` c64 ``) = `` {"shape":[3],"values":["2.0+1.0i","-1.0+3.0i","2.0-1.0i"]} ``

## What to check

- `` result `` (`` array<c64> ``) = `` [{"imaginary":3.0,"real":-1.0},{"imaginary":-1.0,"real":2.0},{"imaginary":1.0,"real":2.0}] ``  
  Absolute tolerance 0, relative tolerance 0
- `` indices `` (`` array<i32> ``) = `` [1,2,0] ``  
  Absolute tolerance 0, relative tolerance 0

## Reference

- Example `` math.polynomial.sort_complex.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.polynomial.sort_complex ``
