# Replace an array element in place

[Open the diagram](main.frog)

Find the selected index and compare it with the same position in the result.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` source `` (`` f64 ``) = `` {"shape":[3],"values":["10","20","30"]} ``
- `` index `` (`` i32 ``) = `` 1 ``
- `` one `` (`` f64 ``) = `` 1 ``

## What to check

- `` result `` (`` array<f64> ``) = `` [10,21,30] ``  
  Exact match
- `` original `` (`` array<f64> ``) = `` [10,20,30] ``  
  Exact match

## Reference

- Example `` structure.ipe.array_index_replace ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` structures.in_place_element_structure ``, `` numeric.add ``
