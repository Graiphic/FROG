# Array To Cluster ignores excess elements

[Open the diagram](main.frog)

The configured three fields receive the first three I32 elements in index order. The fourth input element is ignored. No default provider is needed.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-array `` (`` i32 ``) = `` {"shape":[4],"values":["1","2","3","99"]} ``

## What to check

- `` result `` (`` cluster<"element1":i32,"element2":i32,"element3":i32> ``) = `` {"element1":1,"element2":2,"element3":3} ``  
  Exact match

## Reference

- Example `` array.to-cluster.excess ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` array.conversion.array_to_cluster ``, `` cluster.conversion.array_to_cluster ``
