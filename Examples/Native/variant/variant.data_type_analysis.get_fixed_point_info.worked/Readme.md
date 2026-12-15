# Inspect a double as fixed-point data

[Open the diagram](examen-virgule-fixe.frog)

Check the diagnostic when the input is a double.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-variant `` (`` f64 ``) = `` 12.5 ``

## What to check

- `` error out `` [`` error_out ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":678210,"source":"Get Fixed-Point Information requires a real FXP Source type and representation contract; the current admitted FROG types contain no FXP metadata.","status":true} ``  
  Exact match

## Reference

- Example `` variant.data_type_analysis.get_fixed_point_info.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` variant.data_type_analysis.get_fixed_point_info ``, `` variant.to_variant ``
