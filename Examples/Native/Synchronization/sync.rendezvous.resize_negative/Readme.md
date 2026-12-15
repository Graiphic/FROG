# Lower the rendezvous threshold

[Open the diagram](main.frog)

Subtract one from the initial count of three.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` create-size `` (`` i32 ``) = `` 3 ``
- `` delta `` (`` i32 ``) = `` -1 ``

## What to check

- `` new_size `` (`` i32 ``) = `` 2 ``  
  Exact match
- `` error_status `` (`` bool ``) = `` false ``  
  Exact match
- `` error_code `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` sync.rendezvous.resize_negative ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` synchronization.rendezvous.resize ``, `` synchronization.rendezvous.create ``, `` synchronization.rendezvous.destroy ``
