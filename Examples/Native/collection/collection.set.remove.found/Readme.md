# Remove From Set — present element

[Open the diagram](main.frog)

Set removal preserves every other element and reports a missing element separately. No fabricated replacement is inserted.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-element `` (`` i32 ``) = `` 2 ``

## What to check

- `` result `` (`` set<i32> ``) = `` {"elements":[1,3]} ``  
  Exact match
- `` missing `` (`` bool ``) = `` false ``  
  Exact match

## Reference

- Example `` collection.set.remove.found ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` collection.set.remove ``
