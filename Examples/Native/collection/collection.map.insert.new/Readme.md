# Insert Into Map — new

[Open the diagram](main.frog)

Insertion preserves the exact Map<K,V> model and reports separately whether the key already existed and its value remained unchanged.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-key `` (`` string ``) = `` "C" ``
- `` input-value `` (`` i32 ``) = `` 30 ``

## What to check

- `` result `` (`` map<string,i32> ``) = `` {"entries":[{"key":"A","value":10},{"key":"B","value":20},{"key":"C","value":30}]} ``  
  Exact match
- `` already `` (`` bool ``) = `` false ``  
  Exact match
- `` unchanged `` (`` bool ``) = `` false ``  
  Exact match

## Reference

- Example `` collection.map.insert.new ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` collection.map.insert ``, `` collection.map.constant ``
