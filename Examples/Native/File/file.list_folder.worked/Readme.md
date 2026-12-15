# List TSV files

[Open the diagram](lister-les-releves-tsv.frog)

Use a folder with a.tsv and a text file. Only a.tsv should match.

## Try it

Use absolute paths and disposable data in a writable practice folder. Run a copy in Studio. Inspect the file and error output.

## Saved controls and constants

- `` Working path `` (`` path ``) = `` "" ``
- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-pattern `` (`` string ``) = `` "*.tsv" ``

## What to check

- `` error out `` [`` error_out ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match

Values depending on the selected file or drive can vary. Use the specified fixture for a repeatable comparison.

## Reference

- Example `` file.list_folder.worked ``
- Profile `` studio-draft ``
- Mode `` interactive ``
- Backends `` simulation ``
- Palette `` file.list_folder ``
