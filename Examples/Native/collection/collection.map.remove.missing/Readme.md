# Remove From Map — missing key

[Open the diagram](main.frog)

Removal emits a new Map and the removed value. A missing key preserves the Map and returns the intrinsic I32 default with key_not_found true.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-key `` (`` string ``) = `` "missing" ``

## What to check

- `` result `` (`` map<string,i32> ``) = `` {"entries":[{"key":"A","value":10},{"key":"B","value":20}]} ``  
  Exact match
- `` removed `` (`` i32 ``) = `` 0 ``  
  Exact match
- `` not-found `` (`` bool ``) = `` true ``  
  Exact match

## Reference

- Example `` collection.map.remove.missing ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` collection.map.remove ``
