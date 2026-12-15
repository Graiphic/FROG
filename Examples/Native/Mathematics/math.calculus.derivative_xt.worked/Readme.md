# Derivative x(t)

[Open the diagram](derivative_xt.frog)

Differentiate the sampled values [1,4,9] at a half-unit interval with the supplied boundary conditions. The derivative is [6,8,12].

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[3],"values":["1","4","9"]} ``
- `` input-initial_condition `` (`` f64 ``) = `` {"shape":[2],"values":["-2","3"]} ``
- `` input-final_condition `` (`` f64 ``) = `` {"shape":[2],"values":["16","25"]} ``
- `` input-dt `` (`` f64 ``) = `` 0.5 ``
- `` input-method `` (`` u16 ``) = `` 0 ``

## What to check

- `` dx_dt `` (`` array<f64> ``) = `` [6,8,12] ``  
  Absolute tolerance 2e-11, relative tolerance 2e-11

## Reference

- Example `` math.calculus.derivative_xt.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.calculus.derivative_xt ``
