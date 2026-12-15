# Get Array Information

[Open the diagram](get_array_info.frog)

Inspect a two-row matrix. Read the array rank, independently of the values it contains.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-variant `` (`` f64 ``) = `` {"shape":[2,2],"values":["2","3","4","5"]} ``

## What to check

- `` number_of_dimensions `` (`` i32 ``) = `` 2 ``  
  Exact match
- `` error_out `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match

## Reference

- Example `` variant.data_type_analysis.get_array_info.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` variant.data_type_analysis.get_array_info ``, `` variant.to_variant ``
