# Search Ordered Table

[Open the diagram](search_ordered_table.frog)

Locate 25 halfway between 20 and 30 in a zero-based ordered table. The fractional index is 1.5.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-ordered_x_array `` (`` f64 ``) = `` {"shape":[4],"values":["10","20","30","40"]} ``
- `` input-x_value `` (`` f64 ``) = `` 25 ``
- `` input-starting_index `` (`` i32 ``) = `` 0 ``

## What to check

- `` fractional_index `` (`` f64 ``) = `` 1.5 ``  
  Absolute tolerance 2e-12, relative tolerance 2e-12

## Reference

- Example `` math.interpolation.search_ordered_table.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` math.interpolation.search_ordered_table ``
