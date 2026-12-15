# Search 1D String Array

[Open the diagram](search_1d_array.frog)

With value = ["dog", "CAT2", "cat99"], regular_expression = "cat[0-9]+", ignore_case = false, start_index = 0, Run displays result = "cat99", index_of_element = 2.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` string ``) = `` {"shape":[3],"values":["dog","CAT2","cat99"]} ``
- `` input-regular_expression `` (`` string ``) = `` "cat[0-9]+" ``
- `` input-ignore_case `` (`` bool ``) = `` false ``
- `` input-start_index `` (`` i32 ``) = `` 0 ``

## What to check

- `` result `` (`` string ``) = `` "cat99" ``  
  Exact match
- `` index_of_element `` (`` i32 ``) = `` 2 ``  
  Exact match

## Reference

- Example `` string.search_1d_array.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.search_1d_array ``
