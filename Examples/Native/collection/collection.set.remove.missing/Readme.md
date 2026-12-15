# Remove From Set — missing element

[Open the diagram](main.frog)

Set removal preserves every other element and reports a missing element separately. No fabricated replacement is inserted.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-element `` (`` i32 ``) = `` 8 ``

## What to check

- `` result `` (`` set<i32> ``) = `` {"elements":[1,2,3]} ``  
  Exact match
- `` missing `` (`` bool ``) = `` true ``  
  Exact match

## Reference

- Example `` collection.set.remove.missing ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` collection.set.remove ``
