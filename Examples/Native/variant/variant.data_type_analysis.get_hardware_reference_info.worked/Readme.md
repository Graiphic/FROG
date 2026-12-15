# Inspect a double as a hardware reference

[Open the diagram](reference-materielle.frog)

Compare the given numeric type with the required hardware reference.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-variant `` (`` f64 ``) = `` 12.5 ``

## What to check

- `` error out `` [`` error_out ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":678210,"source":"Hardware reference information requires an actual declared hardware-tag type/provider; no tag data is fabricated from a String or ordinary reference.","status":true} ``  
  Exact match

## Reference

- Example `` variant.data_type_analysis.get_hardware_reference_info.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` variant.data_type_analysis.get_hardware_reference_info ``, `` variant.to_variant ``
