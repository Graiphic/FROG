# Match a signed 64-bit case

[Open the diagram](main.frog)

Check that the signed selector chooses the exact integer branch.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` selector `` (`` i64 ``) = `` 9007199254740993 ``
- `` seed `` (`` i64 ``) = `` 40 ``
- `` fallback `` (`` i64 ``) = `` 99 ``

## What to check

- `` result `` (`` i64 ``) = `` 41 ``  
  Exact match

## Reference

- Example `` structure.case.i64.exact ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` structures.case_structure ``, `` numeric.increment ``
