# Edit only — Fit three points within bounds

[Open the diagram](ajuster-trois-mesures-avec-bornes.frog)

Compare the bounds with the line through (0, 1), (1, 3) and (2, 5).

## Try it

Edit only. Move a node on a copy, save and reopen it. Check the types, values and connections. No Run is required.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-x `` (`` f64 ``) = `` {"shape":[3],"values":["0","1","2"]} ``
- `` input-y `` (`` f64 ``) = `` {"shape":[3],"values":["1","3","5"]} ``
- `` input-weight `` (`` f64 ``) = `` {"shape":[3],"values":["1","1","1"]} ``
- `` input-initial_parameters `` (`` f64 ``) = `` {"shape":[2],"values":["0","1"]} ``

## What to check

Compare the reopened drawing with the original. Check each connection and the saved data types.

## Reference

- Example `` math.fitting.constrained_nonlinear_curve_fit.worked ``
- Profile `` studio-draft ``
- Mode `` persistence ``
- Backends editor only
- Palette `` math.fitting.constrained_nonlinear_curve_fit ``
