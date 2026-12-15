# Raise the rendezvous threshold

[Open the diagram](main.frog)

Add two to the initial count of three. The input specifies a change in size.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` create-size `` (`` i32 ``) = `` 3 ``
- `` delta `` (`` i32 ``) = `` 2 ``

## What to check

- `` new_size `` (`` i32 ``) = `` 5 ``  
  Exact match
- `` error_status `` (`` bool ``) = `` false ``  
  Exact match
- `` error_code `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` sync.rendezvous.resize_positive ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` synchronization.rendezvous.resize ``, `` synchronization.rendezvous.create ``, `` synchronization.rendezvous.destroy ``
