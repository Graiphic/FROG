# Request a temporary TSV path

[Open the diagram](demander-un-chemin-temporaire-pour-un-releve.frog)

Verify that a path is returned before any file is created.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-extension `` (`` string ``) = `` "tsv" ``

## What to check

- `` Result `` [`` result ``] (`` bool ``) = `` true ``  
  Exact match
- `` error out `` [`` error_out ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match

## Reference

- Example `` path.generate_temporary_file.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` path.generate_temporary_file ``, `` path.is_not_empty ``
