# Keep two occurrences independent

[Open the diagram](main.frog)

Signal A and poll B. Only the wait on B should time out.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` wait-a-ignore `` (`` bool ``) = `` false ``
- `` wait-b-timeout `` (`` i32 ``) = `` 0 ``
- `` wait-b-ignore `` (`` bool ``) = `` false ``

## What to check

- `` a_timed_out `` (`` bool ``) = `` false ``  
  Exact match
- `` b_timed_out `` (`` bool ``) = `` true ``  
  Exact match

## Reference

- Example `` sync.occurrence.distinct_nodes ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` synchronization.occurrences.generate ``, `` synchronization.occurrences.set ``, `` synchronization.occurrences.wait ``
