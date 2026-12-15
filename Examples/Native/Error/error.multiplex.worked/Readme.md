# Merge two error paths

[Open the diagram](regrouper-deux-voies-d-erreur.frog)

The first path is clear. Check that the second path supplies error 17.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in 1 `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` error in 2 `` (`` cluster:bool|i32|string ``) = `` {"status":true,"code":17,"source":"Mesure"} ``

## What to check

- `` error out `` [`` error_out ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":17,"source":"Mesure","status":true} ``  
  Exact match

## Reference

- Example `` error.multiplex.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` error.multiplex ``
