# Integral x(t)

[Open the diagram](integral_xt.frog)

Integrate samples [1,4,9] at an interval of 0.5 using the displayed method and boundary values.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[3],"values":["1","4","9"]} ``
- `` input-initial_condition `` (`` f64 ``) = `` {"shape":[2],"values":["-2","3"]} ``
- `` input-final_condition `` (`` f64 ``) = `` {"shape":[2],"values":["16","25"]} ``
- `` input-dt `` (`` f64 ``) = `` 0.5 ``
- `` input-integration_method `` (`` i32 ``) = `` 0 ``

## What to check

- `` integral_x `` (`` array<f64> ``) = `` [-0.25,1,4.25] ``  
  Absolute tolerance 2e-11, relative tolerance 2e-11

## Reference

- Example `` math.calculus.integral_xt.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.calculus.integral_xt ``
