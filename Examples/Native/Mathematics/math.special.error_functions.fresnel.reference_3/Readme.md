# Fresnel — reference 3

[Open the diagram](main.frog)

Evaluates normalized C(q)=integral(0,q,cos(pi*t*t/2),dt) and S(q)=integral(0,q,sin(pi*t*t/2),dt).

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` -0.5 ``

## What to check

- `` output-cosine_integral `` (`` f64 ``) = `` 0.4923442258714464 ``  
  Absolute tolerance 2e-13, relative tolerance 2e-13
- `` output-sine_integral `` (`` f64 ``) = `` 0.06473243285999927 ``  
  Absolute tolerance 2e-13, relative tolerance 2e-13

## Reference

- Example `` math.special.error_functions.fresnel.reference_3 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.special.error_functions.fresnel ``
