# Select a Boolean case

[Open the diagram](main.frog)

Follow the matching Boolean branch from its input tunnel to the shared exit.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` selector `` (`` bool ``) = `` true ``
- `` seed `` (`` i64 ``) = `` 40 ``
- `` fallback `` (`` i64 ``) = `` 99 ``

## What to check

- `` result `` (`` i64 ``) = `` 41 ``  
  Exact match

## Reference

- Example `` structure.case.bool.true ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` structures.case_structure ``, `` numeric.increment ``
