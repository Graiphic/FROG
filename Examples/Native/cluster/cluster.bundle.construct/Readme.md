# Construct a heterogeneous Cluster

[Open the diagram](main.frog)

Without an incoming Cluster, Bundle constructs its ordered heterogeneous schema. The Cluster keeps individual exact field values.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-element1 `` (`` i64 ``) = `` 9007199254740993 ``
- `` input-element2 `` (`` string ``) = `` "FROG" ``
- `` input-element3 `` (`` bool ``) = `` true ``

## What to check

- `` number `` (`` i64 ``) = `` 9007199254740993 ``  
  Exact match
- `` text `` (`` string ``) = `` "FROG" ``  
  Exact match
- `` flag `` (`` bool ``) = `` true ``  
  Exact match

## Reference

- Example `` cluster.bundle.construct ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` cluster.bundle ``, `` cluster.unbundle ``
