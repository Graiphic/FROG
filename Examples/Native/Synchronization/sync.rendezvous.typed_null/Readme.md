# Invalid rendezvous reference

[Open the diagram](main.frog)

Check the type of the empty handle before attempting a wait.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` wait-timeout `` (`` i32 ``) = `` 0 ``

## What to check

- `` timed_out `` (`` bool ``) = `` true ``  
  Exact match
- `` error_status `` (`` bool ``) = `` true ``  
  Exact match
- `` error_code `` (`` i32 ``) = `` 4 ``  
  Exact match

## Reference

- Example `` sync.rendezvous.typed_null ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` synchronization.rendezvous.wait ``, `` application_control.reference ``
