# Detect an incompatible custom reference

[Open the diagram](reference-typee.frog)

Check the returned diagnostic for a mismatched reference type.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-variant `` (`` f64 ``) = `` 12.5 ``

## What to check

- `` error out `` [`` error_out ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":678210,"source":"Get User-Defined Refnum Information requires an installed foreign resource type with authoritative class/type/user-data metadata; an ordinary GS reference is not a NI user-defined refnum.","status":true} ``  
  Exact match

## Reference

- Example `` variant.data_type_analysis.get_user_defined_refnum_info.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` variant.data_type_analysis.get_user_defined_refnum_info ``, `` variant.to_variant ``
