# PseudoInv

[Open the diagram](pseudoinverse.frog)

Check the pseudoinverse B by comparing A times B times A with A.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-a `` (`` f64 ``) = `` {"shape":[2,2],"values":["2","0","0","0"]} ``

## What to check

- `` result `` (`` array<f64,rank=2> ``) = `` {"elements":[0.5,0,0,0],"shape":[2,2]} ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.linear_algebra.pseudoinverse.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.linear_algebra.pseudoinverse ``
