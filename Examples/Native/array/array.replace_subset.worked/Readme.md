# Replace Array Subset

[Open the diagram](replace_subset.frog)

With array = [-3, 1, -1, 5], index = 1, subset = 5, Run displays result = [-3, 5, -1, 5].

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-array `` (`` i32 ``) = `` {"shape":[4],"values":["-3","1","-1","5"]} ``
- `` input-index `` (`` i32 ``) = `` 1 ``
- `` input-subset `` (`` i32 ``) = `` 5 ``

## What to check

- `` result `` (`` array<i32> ``) = `` [-3,5,-1,5] ``  
  Exact match

## Reference

- Example `` array.replace_subset.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` array.replace_subset ``
