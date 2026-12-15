# Cluster To Array promotes numeric fields

[Open the diagram](main.frog)

I16 and I32 fields promote to the resolver's common I32 element type. Field order determines array order. Stable field IDs remain in the original Cluster.

## Try it

Run the example with the saved inputs.

## What to check

- `` result `` (`` array<i32> ``) = `` [-3,70000] ``  
  Exact match

## Reference

- Example `` cluster.to-array.promotion ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` cluster.conversion.cluster_to_array ``, `` array.conversion.cluster_to_array ``
