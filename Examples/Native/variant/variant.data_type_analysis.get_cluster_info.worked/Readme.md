# Inspect measurement cluster fields

[Open the diagram](champs-du-cluster.frog)

Compare the field names with the stored cluster definition.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``

## What to check

- `` error out `` [`` error_out ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match
- `` Items `` [`` size ``] (`` i32 ``) = `` 2 ``  
  Exact match

## Reference

- Example `` variant.data_type_analysis.get_cluster_info.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` variant.data_type_analysis.get_cluster_info ``, `` array.size ``, `` variant.to_variant ``
