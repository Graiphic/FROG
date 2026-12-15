# Is Or Contains G Type

[Open the diagram](is_or_contains_g_type.frog)

Determine whether an ordinary DBL value contains a G type. Read the Boolean result and the error output.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-variant `` (`` f64 ``) = `` 12.5 ``

## What to check

- `` is_or_contains_g_type `` (`` bool ``) = `` false ``  
  Exact match
- `` error_out `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match

## Reference

- Example `` variant.data_type_analysis.is_or_contains_g_type.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` variant.data_type_analysis.is_or_contains_g_type ``, `` variant.to_variant ``
