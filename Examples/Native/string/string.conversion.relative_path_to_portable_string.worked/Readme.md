# Relative Path To Portable String

[Open the diagram](relative_path_to_portable_string.frog)

With value = "a\\b\\c", Run displays result = "a/b/c", error_out = {"status": false, "code": 0, "source": ""}.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` path ``) = `` "a\\b\\c" ``

## What to check

- `` result `` (`` string ``) = `` "a/b/c" ``  
  Exact match
- `` error_out `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match

## Reference

- Example `` string.conversion.relative_path_to_portable_string.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.conversion.relative_path_to_portable_string ``
