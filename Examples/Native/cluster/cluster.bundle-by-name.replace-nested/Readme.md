# Replace one nested Cluster field

[Open the diagram](main.frog)

Replacing Config.Offset preserves the nested Name and outer Enabled fields. The selection uses persistent field identities, independently from their displayed names.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-element1 `` (`` i64 ``) = `` -7 ``

## What to check

- `` offset `` (`` i64 ``) = `` -7 ``  
  Exact match
- `` name `` (`` string ``) = `` "kept" ``  
  Exact match
- `` enabled `` (`` bool ``) = `` true ``  
  Exact match

## Reference

- Example `` cluster.bundle-by-name.replace-nested ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` cluster.bundle_by_name ``, `` cluster.unbundle_by_name ``
