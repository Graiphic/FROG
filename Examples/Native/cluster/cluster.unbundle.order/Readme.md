# Unbundle preserves field order and exact types

[Open the diagram](main.frog)

The incoming Cluster fixes the positional output count and types. Its I64 field must remain exact, and the String is a separate output terminal.

## Try it

Run the example with the saved inputs.

## What to check

- `` number `` (`` i64 ``) = `` 9007199254740993 ``  
  Exact match
- `` text `` (`` string ``) = `` "kept" ``  
  Exact match

## Reference

- Example `` cluster.unbundle.order ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` cluster.unbundle ``
