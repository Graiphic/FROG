# Is Error Cluster — examine the type of a Variant

[Open the diagram](main.frog)

Box I32 17 and a Cluster with status, code and source fields. Is Error Cluster reports false for the number and true for the error record.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` number `` (`` i32 ``) = `` 17 ``

## What to check

- `` number-is-error `` (`` bool ``) = `` false ``  
  Exact match
- `` record-is-error `` (`` bool ``) = `` true ``  
  Exact match

## Reference

- Example `` variant.is-error-cluster.typed-inputs ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` variant.data_type_analysis.is_error_cluster ``, `` variant.to_variant ``, `` cluster.constant ``
