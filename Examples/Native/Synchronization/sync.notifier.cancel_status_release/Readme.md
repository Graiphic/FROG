# Inspect, cancel and release a notifier

[Open the diagram](main.frog)

Read 42 without consuming it. Cancel the notification before polling again.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` value `` (`` f64 ``) = `` 42 ``
- `` wait-timeout `` (`` i32 ``) = `` 0 ``

## What to check

- `` latest `` (`` f64 ``) = `` 42 ``  
  Exact match
- `` notification `` (`` f64 ``) = `` 0 ``  
  Exact match
- `` timed_out `` (`` bool ``) = `` true ``  
  Exact match
- `` last `` (`` f64 ``) = `` 0 ``  
  Exact match
- `` error_status `` (`` bool ``) = `` false ``  
  Exact match
- `` error_code `` (`` i32 ``) = `` 0 ``  
  Exact match
- `` canceled `` (`` f64 ``) = `` 42 ``  
  Exact match

## Reference

- Example `` sync.notifier.cancel_status_release ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` synchronization.notifier.obtain ``, `` synchronization.notifier.send ``, `` synchronization.notifier.status ``, `` synchronization.notifier.wait ``, `` synchronization.notifier.release ``, `` synchronization.notifier.cancel ``
