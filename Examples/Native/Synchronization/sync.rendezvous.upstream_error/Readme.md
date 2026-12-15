# Destroy a rendezvous after an error

[Open the diagram](main.frog)

Error 77 prevents waiting and resizing. Destroy still releases the resource.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` wait-timeout `` (`` i32 ``) = `` -1 ``
- `` delta `` (`` i32 ``) = `` 1 ``

## What to check

- `` timed_out `` (`` bool ``) = `` true ``  
  Exact match
- `` size `` (`` i32 ``) = `` 2 ``  
  Exact match
- `` waiting `` (`` i32 ``) = `` 0 ``  
  Exact match
- `` error_status `` (`` bool ``) = `` true ``  
  Exact match
- `` error_code `` (`` i32 ``) = `` 77 ``  
  Exact match

## Reference

- Example `` sync.rendezvous.upstream_error ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` synchronization.rendezvous.wait ``, `` synchronization.rendezvous.resize ``, `` synchronization.rendezvous.destroy ``, `` synchronization.rendezvous.status ``
