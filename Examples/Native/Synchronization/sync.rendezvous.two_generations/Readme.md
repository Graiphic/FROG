# Three participants and two rounds

[Open the diagram](main.frog)

All three branches must finish both rounds before the rendezvous closes.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` create-size `` (`` i32 ``) = `` 3 ``
- `` wait-0-0-timeout `` (`` i32 ``) = `` -1 ``
- `` wait-0-1-timeout `` (`` i32 ``) = `` -1 ``
- `` wait-1-0-timeout `` (`` i32 ``) = `` -1 ``
- `` wait-1-1-timeout `` (`` i32 ``) = `` -1 ``
- `` wait-2-0-timeout `` (`` i32 ``) = `` -1 ``
- `` wait-2-1-timeout `` (`` i32 ``) = `` -1 ``

## What to check

- `` timed_out_0_0 `` (`` bool ``) = `` false ``  
  Exact match
- `` timed_out_0_1 `` (`` bool ``) = `` false ``  
  Exact match
- `` timed_out_1_0 `` (`` bool ``) = `` false ``  
  Exact match
- `` timed_out_1_1 `` (`` bool ``) = `` false ``  
  Exact match
- `` timed_out_2_0 `` (`` bool ``) = `` false ``  
  Exact match
- `` timed_out_2_1 `` (`` bool ``) = `` false ``  
  Exact match

## Reference

- Example `` sync.rendezvous.two_generations ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` synchronization.rendezvous.wait ``, `` synchronization.rendezvous.create ``, `` synchronization.rendezvous.destroy ``
