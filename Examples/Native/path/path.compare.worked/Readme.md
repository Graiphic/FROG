# Compare Paths

[Open the diagram](compare.frog)

Compare the paths C:/data and C:/data/logs. The child lies inside the parent and the relative path is logs.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-path_1 `` (`` path ``) = `` "C:/data" ``
- `` input-path_2 `` (`` path ``) = `` "C:/data/logs" ``

## What to check

- `` relative_path `` (`` path ``) = `` "logs" ``  
  Exact match
- `` path_2_relative_to_path_1 `` (`` bool ``) = `` true ``  
  Exact match
- `` error_out `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match

## Reference

- Example `` path.compare.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` path.compare ``
