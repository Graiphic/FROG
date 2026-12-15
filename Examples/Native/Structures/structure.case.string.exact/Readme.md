# Match a string case

[Open the diagram](main.frog)

Compare the input string with the selected branch label.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` selector `` (`` string ``) = `` "FROG" ``
- `` seed `` (`` i64 ``) = `` 40 ``
- `` fallback `` (`` i64 ``) = `` 99 ``

## What to check

- `` result `` (`` i64 ``) = `` 41 ``  
  Exact match

## Reference

- Example `` structure.case.string.exact ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` structures.case_structure ``, `` numeric.increment ``
