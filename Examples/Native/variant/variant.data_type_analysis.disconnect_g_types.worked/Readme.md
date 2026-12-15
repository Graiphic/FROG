# Remove a measurement type definition

[Open the diagram](mesure-sans-liaison.frog)

Compare the type before and after removing the definition.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-variant `` (`` f64 ``) = `` 12.5 ``

## What to check

- `` error out `` [`` error_out ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match
- `` name `` (`` string ``) = `` "f64" ``  
  Exact match

## Reference

- Example `` variant.data_type_analysis.disconnect_g_types.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` variant.data_type_analysis.disconnect_g_types ``, `` variant.data_type_analysis.get_type_info ``, `` variant.to_variant ``
