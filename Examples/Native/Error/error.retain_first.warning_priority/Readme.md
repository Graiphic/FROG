# Keep the first warning

[Open the diagram](main.frog)

With no errors present, the first warning should reach the output.

## Try it

Run the example with the saved inputs.

## What to check

- `` error_status `` (`` bool ``) = `` false ``  
  Exact match
- `` error_code `` (`` i32 ``) = `` 41 ``  
  Exact match
- `` source `` (`` string ``) = `` "first warning" ``  
  Exact match

## Reference

- Example `` error.retain_first.warning_priority ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` error.constant ``, `` error.retain_first ``, `` cluster.unbundle ``
