# Match an unsigned 64-bit case

[Open the diagram](main.frog)

Read the selector as an unsigned integer and follow its matching tunnel.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` selector `` (`` u64 ``) = `` 18446744073709551615 ``
- `` seed `` (`` i64 ``) = `` 40 ``
- `` fallback `` (`` i64 ``) = `` 99 ``

## What to check

- `` result `` (`` i64 ``) = `` 41 ``  
  Exact match

## Reference

- Example `` structure.case.u64.exact ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` structures.case_structure ``, `` numeric.increment ``
