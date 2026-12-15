# Stirling — reference 2

[Open the diagram](main.frog)

First Stirling term for Gamma at r=abs(x)>0: sqrt(2*pi)*r^(r-1/2)*exp(-r), evaluated in log space.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` 0.25 ``

## What to check

- `` output-value `` (`` f64 ``) = `` 2.760776894086286 ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.gamma.stirling_leading.reference_2 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.gamma.stirling_leading ``
