# Dilogarithm — reference 3

[Open the diagram](main.frog)

Evaluates D(q)=-Li2(1-q)=integral(1,q,ln(t)/(t-1),dt), q=abs(x), following the NI/CVI equation.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` -0.5 ``

## What to check

- `` output-result `` (`` f64 ``) = `` -0.58224052646501245 ``  
  Absolute tolerance 5e-13, relative tolerance 5e-13

## Reference

- Example `` math.special.exponential_integrals.dilogarithm.reference_3 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.special.exponential_integrals.dilogarithm ``
