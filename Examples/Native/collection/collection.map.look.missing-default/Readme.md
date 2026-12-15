# Look In Map — missing-default

[Open the diagram](main.frog)

Lookup does not modify the Map. A missing key returns the connected default, or the exact intrinsic value for V when the default is unwired.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-key `` (`` string ``) = `` "missing" ``
- `` input-default `` (`` i32 ``) = `` 99 ``

## What to check

- `` result `` (`` i32 ``) = `` 99 ``  
  Exact match
- `` not-found `` (`` bool ``) = `` true ``  
  Exact match

## Reference

- Example `` collection.map.look.missing-default ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` collection.map.look ``
