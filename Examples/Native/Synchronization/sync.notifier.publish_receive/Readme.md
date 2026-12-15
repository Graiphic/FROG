# Read the last notification

[Open the diagram](main.frog)

Send 42 before polling. Allow the wait to return the previous notification.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` value `` (`` f64 ``) = `` 42 ``
- `` timeout `` (`` i32 ``) = `` 0 ``
- `` history `` (`` bool ``) = `` false ``

## What to check

- `` received `` (`` f64 ``) = `` 42 ``  
  Exact match
- `` timed_out `` (`` bool ``) = `` false ``  
  Exact match
- `` error_status `` (`` bool ``) = `` false ``  
  Exact match
- `` error_code `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` sync.notifier.publish_receive ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` synchronization.notifier.obtain ``, `` synchronization.notifier.send ``, `` synchronization.notifier.wait ``, `` synchronization.notifier.release ``
