# Build Set — deduplicate and order

[Open the diagram](main.frog)

A Set stores each exact element once. The logical Build rows 3, 1, 3, 2 produce the ordered set 1, 2, 3.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-row:row_0:element `` (`` i32 ``) = `` 3 ``
- `` input-row:row_1:element `` (`` i32 ``) = `` 1 ``
- `` input-row:row_2:element `` (`` i32 ``) = `` 3 ``
- `` input-row:row_3:element `` (`` i32 ``) = `` 2 ``

## What to check

- `` result `` (`` set<i32> ``) = `` {"elements":[1,2,3]} ``  
  Exact match

## Reference

- Example `` collection.set.build.deduplicate ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` collection.set.build ``
