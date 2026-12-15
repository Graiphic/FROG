# Get Common/Relative Paths

[Open the diagram](common_relative.frog)

With path_1 = "C:\\folder\\a", path_2 = "C:\\folder\\a", Run displays common_path = "C:\\folder\\a", path_1_to_common = ".", common_to_path_1 = ".", path_2_to_common = ".", common_to_path_2 = ".".

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-path_1 `` (`` path ``) = `` "C:\\folder\\a" ``
- `` input-path_2 `` (`` path ``) = `` "C:\\folder\\a" ``

## What to check

- `` common_path `` (`` path ``) = `` "C:\\folder\\a" ``  
  Exact match
- `` path_1_to_common `` (`` path ``) = `` "." ``  
  Exact match
- `` common_to_path_1 `` (`` path ``) = `` "." ``  
  Exact match
- `` path_2_to_common `` (`` path ``) = `` "." ``  
  Exact match
- `` common_to_path_2 `` (`` path ``) = `` "." ``  
  Exact match

## Reference

- Example `` path.common_relative.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` path.common_relative ``
