# Bundle — replace-outer

[Open the diagram](main.frog)

An incoming Cluster retains every unwired field. Replacement rows keep their semantic positions even when preceding or intervening rows are unwired.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-element1 `` (`` i64 ``) = `` 9007199254740993 ``
- `` input-element2 `` (`` string ``) = `` "FROG" ``
- `` input-element3 `` (`` bool ``) = `` true ``
- `` first `` (`` i64 ``) = `` -7 ``
- `` last `` (`` bool ``) = `` false ``

## What to check

- `` number `` (`` i64 ``) = `` -7 ``  
  Exact match
- `` text `` (`` string ``) = `` "FROG" ``  
  Exact match
- `` flag `` (`` bool ``) = `` false ``  
  Exact match

## Reference

- Example `` cluster.bundle.replace-outer ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` cluster.bundle ``, `` cluster.unbundle ``
