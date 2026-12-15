# Exponential Integral — reference 3

[Open the diagram](main.frog)

Evaluates E_n(q)=integral(1,infinity,exp(-q*t)/t^n,dt), q=abs(x), with required integer n>=0 and no default order.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` 1 ``
- `` input-n `` (`` i32 ``) = `` 0 ``

## What to check

- `` output-result `` (`` f64 ``) = `` 0.36787944117144233 ``  
  Absolute tolerance 5e-13, relative tolerance 5e-13

## Reference

- Example `` math.special.exponential_integrals.expn.reference_3 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.special.exponential_integrals.expn ``
