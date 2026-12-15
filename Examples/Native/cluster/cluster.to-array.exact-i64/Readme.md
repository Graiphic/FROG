# Cluster To Array preserves homogeneous I64

[Open the diagram](main.frog)

Homogeneous fields retain their exact integer carrier. An integer above 2^53 remains unchanged, and stable Cluster field order determines Array order.

## Try it

Run the example with the saved inputs.

## What to check

- `` result `` (`` array<i64> ``) = `` [9007199254740993,-7] ``  
  Exact match

## Reference

- Example `` cluster.to-array.exact-i64 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` cluster.conversion.cluster_to_array ``, `` array.conversion.cluster_to_array ``
