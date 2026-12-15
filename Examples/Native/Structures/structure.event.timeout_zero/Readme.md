# Handle an immediate timeout

[Open the diagram](main.frog)

With a timeout of zero, the event structure can finish without a user action.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` timeout `` (`` i64 ``) = `` 0 ``
- `` handled `` (`` i64 ``) = `` 7 ``

## What to check

- `` result `` (`` i64 ``) = `` 7 ``  
  Exact match

## Reference

- Example `` structure.event.timeout_zero ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` structures.event_structure ``
