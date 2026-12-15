# Prefer an error to a warning

[Open the diagram](main.frog)

Error 77 takes precedence over the earlier warning 41.

## Try it

Run the example with the saved inputs.

## What to check

- `` error_status `` (`` bool ``) = `` true ``  
  Exact match
- `` error_code `` (`` i32 ``) = `` 77 ``  
  Exact match

## Reference

- Example `` error.retain_first.error_before_warning ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` error.retain_first ``, `` error.constant ``
