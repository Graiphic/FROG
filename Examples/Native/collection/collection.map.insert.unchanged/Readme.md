# Insert Into Map — unchanged

[Open the diagram](main.frog)

Insertion preserves the exact Map<K,V> model and reports separately whether the key already existed and its value remained unchanged.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-key `` (`` string ``) = `` "A" ``
- `` input-value `` (`` i32 ``) = `` 10 ``

## What to check

- `` result `` (`` map<string,i32> ``) = `` {"entries":[{"key":"A","value":10},{"key":"B","value":20}]} ``  
  Exact match
- `` already `` (`` bool ``) = `` true ``  
  Exact match
- `` unchanged `` (`` bool ``) = `` true ``  
  Exact match

## Reference

- Example `` collection.map.insert.unchanged ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` collection.map.insert ``
