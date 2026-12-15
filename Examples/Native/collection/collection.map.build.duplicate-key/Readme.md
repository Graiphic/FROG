# Build Map — last repeated key wins

[Open the diagram](main.frog)

Rows are evaluated in their persisted logical order. The last value supplied for key A replaces the first. The displayed Map is ordered by its declared key comparator.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-row:row_0:key `` (`` string ``) = `` "A" ``
- `` input-row:row_0:value `` (`` i32 ``) = `` 10 ``
- `` input-row:row_1:key `` (`` string ``) = `` "B" ``
- `` input-row:row_1:value `` (`` i32 ``) = `` 20 ``
- `` input-row:row_2:key `` (`` string ``) = `` "A" ``
- `` input-row:row_2:value `` (`` i32 ``) = `` 30 ``

## What to check

- `` result `` (`` map<string,i32> ``) = `` {"entries":[{"key":"A","value":30},{"key":"B","value":20}]} ``  
  Exact match

## Reference

- Example `` collection.map.build.duplicate-key ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` collection.map.build ``
