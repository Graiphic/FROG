# Get Type Information

[Open the diagram](get_type_info.frog)

Inspect a double value of 12.5. The type name is f64 and the value has no type definition.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-variant `` (`` f64 ``) = `` 12.5 ``

## What to check

- `` name `` (`` string ``) = `` "f64" ``  
  Exact match
- `` type_definition `` (`` bool ``) = `` false ``  
  Exact match
- `` error_out `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match

## Reference

- Example `` variant.data_type_analysis.get_type_info.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` variant.data_type_analysis.get_type_info ``, `` variant.to_variant ``
