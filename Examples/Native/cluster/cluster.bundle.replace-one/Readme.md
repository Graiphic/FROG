# Replace one ordered Cluster field

[Open the diagram](main.frog)

The incoming Cluster fixes its field order and types. Only the wired first field is replaced. The String and Boolean values remain unchanged.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-element1 `` (`` i64 ``) = `` 9007199254740993 ``
- `` input-element2 `` (`` string ``) = `` "FROG" ``
- `` input-element3 `` (`` bool ``) = `` true ``
- `` updated `` (`` i64 ``) = `` -7 ``

## What to check

- `` number `` (`` i64 ``) = `` -7 ``  
  Exact match
- `` text `` (`` string ``) = `` "FROG" ``  
  Exact match
- `` flag `` (`` bool ``) = `` true ``  
  Exact match

## Reference

- Example `` cluster.bundle.replace-one ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` cluster.bundle ``, `` cluster.unbundle ``
