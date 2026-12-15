# Insert Into Set — new element

[Open the diagram](main.frog)

Set insertion preserves exact element type and reports whether the element was already included. Repeated insertion does not duplicate it.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-element `` (`` i32 ``) = `` 4 ``

## What to check

- `` result `` (`` set<i32> ``) = `` {"elements":[1,2,3,4]} ``  
  Exact match
- `` already `` (`` bool ``) = `` false ``  
  Exact match

## Reference

- Example `` collection.set.insert.new ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` collection.set.insert ``, `` collection.set.constant ``
