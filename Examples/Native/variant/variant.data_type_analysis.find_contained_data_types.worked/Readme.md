# Find nested measurement types

[Open the diagram](types-contenus.frog)

Follow the measurement into the type list and inspect the diagnostic.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-check_refnums `` (`` bool ``) = `` false ``
- `` input-data `` (`` f64 ``) = `` 1.0 ``

## What to check

- `` error out `` [`` error_out ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match
- `` Has type `` [`` contains_data_type ``] (`` bool ``) = `` true ``  
  Exact match

## Reference

- Example `` variant.data_type_analysis.find_contained_data_types.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` variant.data_type_analysis.find_contained_data_types ``, `` variant.to_variant ``, `` variant.data_type_analysis.get_type_info ``
