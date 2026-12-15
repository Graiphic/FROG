# Invalid semaphore reference

[Open the diagram](main.frog)

Check the invalid handle without creating a live semaphore.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` wait-timeout `` (`` i32 ``) = `` 0 ``

## What to check

- `` timed_out `` (`` bool ``) = `` true ``  
  Exact match
- `` error_status `` (`` bool ``) = `` true ``  
  Exact match
- `` error_code `` (`` i32 ``) = `` 1535 ``  
  Exact match

## Reference

- Example `` sync.semaphore.typed_null ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` synchronization.semaphore.acquire ``, `` application_control.reference ``
