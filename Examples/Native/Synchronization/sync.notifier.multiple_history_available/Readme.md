# Keep source identities in notification history

[Open the diagram](main.frog)

Compare the returned references with the input order A, B, A.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` ten `` (`` f64 ``) = `` 10 ``
- `` twenty `` (`` f64 ``) = `` 20 ``
- `` wait-timeout `` (`` i32 ``) = `` 0 ``

## What to check

- `` notifications `` (`` array<f64> ``) = `` [10,20] ``  
  Exact match
- `` timed_out `` (`` bool ``) = `` false ``  
  Exact match
- `` error_status `` (`` bool ``) = `` false ``  
  Exact match
- `` error_code `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` sync.notifier.multiple_history_available ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` synchronization.notifier.obtain ``, `` synchronization.notifier.send ``, `` synchronization.notifier.wait_multiple_history ``, `` synchronization.notifier.release ``, `` array.build ``
