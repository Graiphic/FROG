# Fresnel — reference 2

[Open the diagram](main.frog)

Evaluates normalized C(q)=integral(0,q,cos(pi*t*t/2),dt) and S(q)=integral(0,q,sin(pi*t*t/2),dt).

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` -1 ``

## What to check

- `` output-cosine_integral `` (`` f64 ``) = `` 0.7798934003768229 ``  
  Absolute tolerance 2e-13, relative tolerance 2e-13
- `` output-sine_integral `` (`` f64 ``) = `` 0.43825914739035476 ``  
  Absolute tolerance 2e-13, relative tolerance 2e-13

## Reference

- Example `` math.special.error_functions.fresnel.reference_2 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.special.error_functions.fresnel ``
