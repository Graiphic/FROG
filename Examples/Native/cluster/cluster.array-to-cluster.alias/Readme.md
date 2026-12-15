# Array To Cluster pads missing elements — alternate palette entry

[Open the diagram](main.frog)

The configured Cluster has three fields. Two array elements fill its first fields and the missing final field receives its intrinsic I32 default. Excess array elements would be ignored.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-array `` (`` i32 ``) = `` {"shape":[2],"values":["7","8"]} ``

## What to check

- `` result `` (`` cluster<"element1":i32,"element2":i32,"element3":i32> ``) = `` {"element1":7,"element2":8,"element3":0} ``  
  Exact match

## Reference

- Example `` cluster.array-to-cluster.alias ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` cluster.conversion.array_to_cluster ``, `` array.conversion.array_to_cluster ``
