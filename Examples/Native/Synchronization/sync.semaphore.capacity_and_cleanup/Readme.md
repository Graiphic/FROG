# Semaphore capacity and release

[Open the diagram](main.frog)

Acquire one of two permits. Check the remaining count before and after release.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` obtain-size `` (`` i32 ``) = `` 2 ``
- `` take-timeout `` (`` i32 ``) = `` 0 ``

## What to check

- `` capacity `` (`` i32 ``) = `` 2 ``  
  Exact match
- `` available_held `` (`` i32 ``) = `` 1 ``  
  Exact match
- `` available_restored `` (`` i32 ``) = `` 2 ``  
  Exact match
- `` timed_out `` (`` bool ``) = `` false ``  
  Exact match
- `` error_status `` (`` bool ``) = `` false ``  
  Exact match
- `` error_code `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` sync.semaphore.capacity_and_cleanup ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` synchronization.semaphore.obtain ``, `` synchronization.semaphore.acquire ``, `` synchronization.semaphore.release ``, `` synchronization.semaphore.release_reference ``, `` synchronization.semaphore.status ``
