# Fit on a Sphere

[Open the diagram](fitting_on_sphere.frog)

With x = [3, -1, 1, ...] (6 elements), y = [2, 2, 4, ...] (6 elements), z = [3, 3, 3, ...] (6 elements), Run displays center = [1, 2, 3], radius = 2.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-x `` (`` f64 ``) = `` {"shape":[6],"values":["3","-1","1","1","1","1"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[6],"values":["2","2","4","0","2","2"]} ``
- `` input-z `` (`` f64 ``) = `` {"shape":[6],"values":["3","3","3","3","5","1"]} ``

## What to check

- `` center `` (`` array<f64> ``) = `` [1,2,3] ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10
- `` radius `` (`` f64 ``) = `` 2 ``  
  Absolute tolerance 2e-10, relative tolerance 2e-10

## Reference

- Example `` math.fitting.fitting_on_sphere.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.fitting.fitting_on_sphere ``
