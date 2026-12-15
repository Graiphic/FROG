# Inspect a clear error cluster

[Open the diagram](main.frog)

Check the display path when the incoming record contains no error.

## Try it

Run the example with the saved inputs.

## What to check

- `` error `` (`` bool ``) = `` false ``  
  Exact match
- `` code `` (`` i32 ``) = `` 0 ``  
  Exact match
- `` location `` (`` string ``) = `` "example location" ``  
  Exact match
- `` description `` (`` string ``) = `` "" ``  
  Exact match

## Reference

- Example `` error.display.clean_record ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` error.constant ``, `` error.display ``
