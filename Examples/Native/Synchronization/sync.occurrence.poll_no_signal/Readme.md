# Poll an occurrence without a signal

[Open the diagram](main.frog)

A timeout of zero tests the unsignaled occurrence immediately.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` wait-timeout `` (`` i32 ``) = `` 0 ``

## What to check

- `` timed_out `` (`` bool ``) = `` true ``  
  Exact match

## Reference

- Example `` sync.occurrence.poll_no_signal ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` synchronization.occurrences.wait ``, `` synchronization.occurrences.generate ``
