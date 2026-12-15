# To CSG

[Open the diagram](to_csg.frog)

Convert the real I32 value 7 into a complex value with zero imaginary part.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` i32 ``) = `` 7 ``

## What to check

- `` result `` (`` c32 ``) = `` {"imaginary":0,"real":7} ``  
  Exact match

## Reference

- Example `` numeric.conversion.to_csg.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.conversion.to_csg ``
