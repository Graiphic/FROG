# Wake three waiters with one occurrence

[Open the diagram](main.frog)

Each wait can observe the same signal even if it arrives early.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` wait-0-ignore `` (`` bool ``) = `` false ``
- `` wait-1-ignore `` (`` bool ``) = `` false ``
- `` wait-2-ignore `` (`` bool ``) = `` false ``

## What to check

- `` timed_out_0 `` (`` bool ``) = `` false ``  
  Exact match
- `` timed_out_1 `` (`` bool ``) = `` false ``  
  Exact match
- `` timed_out_2 `` (`` bool ``) = `` false ``  
  Exact match

## Reference

- Example `` sync.occurrence.broadcast ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` synchronization.occurrences.generate ``, `` synchronization.occurrences.set ``, `` synchronization.occurrences.wait ``
