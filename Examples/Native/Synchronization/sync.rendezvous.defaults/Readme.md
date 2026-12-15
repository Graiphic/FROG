# Default rendezvous threshold

[Open the diagram](main.frog)

One participant times out. A change of zero leaves the threshold at two.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` wait-timeout `` (`` i32 ``) = `` 0 ``

## What to check

- `` timed_out `` (`` bool ``) = `` true ``  
  Exact match
- `` size `` (`` i32 ``) = `` 2 ``  
  Exact match
- `` new_size `` (`` i32 ``) = `` 2 ``  
  Exact match
- `` waiting `` (`` i32 ``) = `` 0 ``  
  Exact match
- `` error_status `` (`` bool ``) = `` false ``  
  Exact match
- `` error_code `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` sync.rendezvous.defaults ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` synchronization.rendezvous.create ``, `` synchronization.rendezvous.wait ``, `` synchronization.rendezvous.resize ``, `` synchronization.rendezvous.status ``, `` synchronization.rendezvous.destroy ``
