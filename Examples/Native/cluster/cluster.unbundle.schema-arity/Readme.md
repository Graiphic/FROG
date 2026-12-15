# Unbundle derives its outputs from the incoming Cluster

[Open the diagram](main.frog)

The saved node still records one historical row, while its actual incoming Cluster has three fields. Loading and compilation must expose all three outputs without changing that authored count or losing hidden fields.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` number `` (`` i64 ``) = `` 9007199254740993 ``
- `` text `` (`` string ``) = `` "kept" ``
- `` flag `` (`` bool ``) = `` true ``

## What to check

- `` number-result `` (`` i64 ``) = `` 9007199254740993 ``  
  Exact match
- `` text-result `` (`` string ``) = `` "kept" ``  
  Exact match
- `` flag-result `` (`` bool ``) = `` true ``  
  Exact match

## Reference

- Example `` cluster.unbundle.schema-arity ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` cluster.unbundle ``, `` cluster.bundle ``
