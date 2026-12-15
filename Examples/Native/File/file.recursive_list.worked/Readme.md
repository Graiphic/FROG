# Count files recursively

[Open the diagram](compter-les-releves-dans-une-arborescence.frog)

Use a test folder containing only a.tsv. Expect one matching file.

## Try it

Use absolute paths and disposable data in a writable practice folder. Check the file and error output with the simulation runner. Studio cannot run Recursive File List in this diagram.

## Saved controls and constants

- `` Working path `` (`` path ``) = `` "" ``
- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-pattern `` (`` string ``) = `` "*.tsv" ``
- `` input-exclude_folders `` (`` string ``) = `` {"shape":[1],"values":["archives"]} ``
- `` input-include_llb `` (`` bool ``) = `` false ``
- `` input-continue_on_error `` (`` bool ``) = `` false ``

## What to check

- `` error out `` [`` error_out ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match

Values depending on the selected file or drive can vary. Use the specified fixture for a repeatable comparison.

## Reference

- Example `` file.recursive_list.worked ``
- Profile `` studio-draft ``
- Mode `` interactive ``
- Backends `` simulation ``
- Palette `` file.recursive_list ``
