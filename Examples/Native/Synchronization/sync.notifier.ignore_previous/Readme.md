# Ignore a previous notification

[Open the diagram](main.frog)

Poll for a new signal and verify that the previous value is still available.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` value `` (`` f64 ``) = `` 42 ``
- `` wait-timeout `` (`` i32 ``) = `` 0 ``
- `` ignore `` (`` bool ``) = `` true ``

## What to check

- `` latest `` (`` f64 ``) = `` 42 ``  
  Exact match
- `` notification `` (`` f64 ``) = `` 0 ``  
  Exact match
- `` timed_out `` (`` bool ``) = `` true ``  
  Exact match
- `` last `` (`` f64 ``) = `` 42 ``  
  Exact match
- `` error_status `` (`` bool ``) = `` false ``  
  Exact match
- `` error_code `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` sync.notifier.ignore_previous ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` synchronization.notifier.obtain ``, `` synchronization.notifier.send ``, `` synchronization.notifier.status ``, `` synchronization.notifier.wait ``, `` synchronization.notifier.release ``
