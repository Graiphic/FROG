# Read a nested field by stable identity

[Open the diagram](main.frog)

The displayed Config.Offset path resolves the stable IDs config-id / offset-id. Unrelated fields are not read or rebuilt.

## Try it

Run the example with the saved inputs.

## What to check

- `` result `` (`` i64 ``) = `` 9007199254740993 ``  
  Exact match

## Reference

- Example `` cluster.unbundle-by-name.nested ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` cluster.unbundle_by_name ``
