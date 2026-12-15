# Get Numeric Information

[Open the diagram](get_numeric_info.frog)

Inspect an I32 numeric value. It has no enumeration names and inspection completes successfully.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-variant `` (`` i32 ``) = `` 42 ``

## What to check

- `` enum_names `` (`` array<string> ``) = `` [] ``  
  Exact match
- `` error_out `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match

## Reference

- Example `` variant.data_type_analysis.get_numeric_info.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` variant.data_type_analysis.get_numeric_info ``, `` variant.to_variant ``
