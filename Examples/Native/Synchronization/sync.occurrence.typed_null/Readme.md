# Invalid occurrence reference

[Open the diagram](main.frog)

Check the empty reference without creating an occurrence.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` wait-ignore `` (`` bool ``) = `` false ``

## What to check

- `` timed_out `` (`` bool ``) = `` true ``  
  Exact match

## Reference

- Example `` sync.occurrence.typed_null ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` synchronization.occurrences.wait ``, `` application_control.reference ``
