# Variant preserves a named Cluster

[Open the diagram](main.frog)

The typed Variant retains the Cluster field identities and values. The same Cluster is used only as a schema witness for unboxing. It is not substituted for the payload.

## Try it

Run the example with the saved inputs.

## What to check

- `` number `` (`` i64 ``) = `` 9007199254740993 ``  
  Exact match
- `` text `` (`` string ``) = `` "kept" ``  
  Exact match

## Reference

- Example `` variant.cluster-roundtrip ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` variant.to_variant ``, `` variant.to_data ``, `` cluster.unbundle ``
