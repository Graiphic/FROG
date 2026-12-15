# Poll a full semaphore

[Open the diagram](main.frog)

The first call takes the only permit. The second call must time out immediately.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` take-timeout `` (`` i32 ``) = `` 0 ``
- `` poll-timeout `` (`` i32 ``) = `` 0 ``

## What to check

- `` first_timeout `` (`` bool ``) = `` false ``  
  Exact match
- `` second_timeout `` (`` bool ``) = `` true ``  
  Exact match
- `` error_status `` (`` bool ``) = `` false ``  
  Exact match
- `` error_code `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` sync.semaphore.poll_saturated ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` synchronization.semaphore.acquire ``, `` synchronization.semaphore.obtain ``, `` synchronization.semaphore.release ``, `` synchronization.semaphore.release_reference ``
