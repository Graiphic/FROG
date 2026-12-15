# Distinguish a double from a reference

[Open the diagram](distinguer-un-dbl-d-une-reference.frog)

Follow the input type to the reference inspection diagnostic.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-variant `` (`` f64 ``) = `` 12.5 ``

## What to check

- `` error out `` [`` error_out ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":678210,"source":"Get Refnum Information requires a Reference payload.","status":true} ``  
  Exact match

## Reference

- Example `` variant.data_type_analysis.get_refnum_info.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` variant.data_type_analysis.get_refnum_info ``, `` variant.to_variant ``
