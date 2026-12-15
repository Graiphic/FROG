# Avoid replaying an old notification

[Open the diagram](main.frog)

Visit A, B and A again. The last wait must skip the signal already observed.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` ten `` (`` f64 ``) = `` 10 ``
- `` twenty `` (`` f64 ``) = `` 20 ``
- `` count `` (`` i64 ``) = `` 3 ``
- `` wait-timeout `` (`` i32 ``) = `` 0 ``

## What to check

- `` samples `` (`` array<f64> ``) = `` [10,20,0] ``  
  Exact match
- `` timeouts `` (`` array<bool> ``) = `` [false,false,true] ``  
  Exact match
- `` error_status `` (`` bool ``) = `` false ``  
  Exact match
- `` error_code `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` sync.notifier.history_a_b_a ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` synchronization.notifier.obtain ``, `` synchronization.notifier.send ``, `` synchronization.notifier.wait_history ``, `` synchronization.notifier.release ``, `` array.build ``, `` structures.for_loop ``
