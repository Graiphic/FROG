# Detect an incompatible hardware reference

[Open the diagram](materiel-type.frog)

Compare the supplied type with the custom hardware reference type.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-variant `` (`` f64 ``) = `` 12.5 ``

## What to check

- `` error out `` [`` error_out ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":678210,"source":"Hardware reference information requires an actual declared hardware-tag type/provider; no tag data is fabricated from a String or ordinary reference.","status":true} ``  
  Exact match

## Reference

- Example `` variant.data_type_analysis.get_user_defined_hardware_reference_info.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` variant.data_type_analysis.get_user_defined_hardware_reference_info ``, `` variant.to_variant ``
