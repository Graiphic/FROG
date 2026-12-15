# Jacobi Elliptic — reference 1

[Open the diagram](main.frog)

Evaluates Jacobi cn, dn, sn and continuous amplitude phi for real x and parameter m=k (not k squared and not the modulus).

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-argument `` (`` f64 ``) = `` 0 ``
- `` input-parameter `` (`` f64 ``) = `` 0 ``

## What to check

- `` output-cn `` (`` f64 ``) = `` 1.0 ``  
  Absolute tolerance 5e-11, relative tolerance 5e-11
- `` output-dn `` (`` f64 ``) = `` 1.0 ``  
  Absolute tolerance 5e-11, relative tolerance 5e-11
- `` output-sn `` (`` f64 ``) = `` 0.0 ``  
  Absolute tolerance 5e-11, relative tolerance 5e-11
- `` output-amplitude `` (`` f64 ``) = `` 0.0 ``  
  Absolute tolerance 5e-11, relative tolerance 5e-11

## Reference

- Example `` math.special.elliptic_parabolic_functions.jacobi_elliptic.reference_1 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.special.elliptic_parabolic_functions.jacobi_elliptic ``
