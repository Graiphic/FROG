# Collect three loop results

[Open the diagram](main.frog)

The indexed exit adds one element to the output array per iteration.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` items `` (`` i64 ``) = `` {"shape":[3],"values":["5","6","7"]} ``
- `` count `` (`` i64 ``) = `` 9 ``

## What to check

- `` result `` (`` array<i64> ``) = `` [5,6,7] ``  
  Exact match

## Reference

- Example `` structure.for.indexed_output ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` structures.for_loop ``, `` array.constant ``
