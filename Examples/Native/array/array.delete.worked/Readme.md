# Delete From Array

[Open the diagram](delete.frog)

With array = [-3, 1, -1, 5], Run displays result = [-3, 1, -1], deleted = 5.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-array `` (`` i32 ``) = `` {"shape":[4],"values":["-3","1","-1","5"]} ``

## What to check

- `` result `` (`` array<i32> ``) = `` [-3,1,-1] ``  
  Exact match
- `` deleted `` (`` i32 ``) = `` 5 ``  
  Exact match

## Reference

- Example `` array.delete.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` array.delete ``
