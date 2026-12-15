# Recover two merged errors

[Open the diagram](retrouver-deux-erreurs-regroupees.frog)

Combine codes 17 and 23 and count the individual errors recovered.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in 1 `` (`` cluster:bool|i32|string ``) = `` {"status":true,"code":17,"source":"Mesure"} ``
- `` error in 2 `` (`` cluster:bool|i32|string ``) = `` {"status":true,"code":23,"source":"Lecture"} ``

## What to check

- `` Items `` [`` size ``] (`` i32 ``) = `` 2 ``  
  Exact match

## Reference

- Example `` error.demultiplex.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` error.demultiplex ``, `` error.multiplex ``, `` array.size ``
