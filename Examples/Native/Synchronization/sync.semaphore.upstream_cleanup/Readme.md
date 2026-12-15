# Release a semaphore after an error

[Open the diagram](main.frog)

Track error 77 through acquisition, release and reference cleanup.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` obtain-size `` (`` i32 ``) = `` 1 ``
- `` take-timeout `` (`` i32 ``) = `` 0 ``

## What to check

- `` capacity `` (`` i32 ``) = `` 1 ``  
  Exact match
- `` available_held `` (`` i32 ``) = `` 0 ``  
  Exact match
- `` available_restored `` (`` i32 ``) = `` 1 ``  
  Exact match
- `` timed_out `` (`` bool ``) = `` false ``  
  Exact match
- `` error_status `` (`` bool ``) = `` true ``  
  Exact match
- `` error_code `` (`` i32 ``) = `` 77 ``  
  Exact match

## Reference

- Example `` sync.semaphore.upstream_cleanup ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` synchronization.semaphore.obtain ``, `` synchronization.semaphore.acquire ``, `` synchronization.semaphore.release ``, `` synchronization.semaphore.release_reference ``, `` synchronization.semaphore.status ``
