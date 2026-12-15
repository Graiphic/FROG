# Clear all three error fields

[Open the diagram](main.frog)

Check the status, code and source after clearing the error cluster.

## Try it

Run the example with the saved inputs.

## What to check

- `` error_status `` (`` bool ``) = `` false ``  
  Exact match
- `` error_code `` (`` i32 ``) = `` 0 ``  
  Exact match
- `` source `` (`` string ``) = `` "" ``  
  Exact match

## Reference

- Example `` error.clear.complete_record ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` error.constant ``, `` error.clear_cluster ``, `` cluster.unbundle ``
