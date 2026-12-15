# Select a case by enum value

[Open the diagram](main.frog)

Match the enum item to the branch that supplies the exit tunnel.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` seed `` (`` i64 ``) = `` 40 ``
- `` fallback `` (`` i64 ``) = `` 99 ``

## What to check

- `` result `` (`` i64 ``) = `` 41 ``  
  Exact match

## Reference

- Example `` structure.case.enum.exact ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` structures.case_structure ``, `` numeric.increment ``, `` numeric.enum_constant ``
