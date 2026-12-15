# Format Into String

[Open the diagram](format_into_string.frog)

With value = 3, format_string = "%.;%x", error_in = {"status": false, "code": 0, "source": ""}, Run displays result = "3", error_out = {"status": false, "code": 0, "source": ""}.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-value `` (`` i32 ``) = `` 3 ``
- `` input-format_string `` (`` string ``) = `` "%.;%x" ``

## What to check

- `` result `` (`` string ``) = `` "3" ``  
  Exact match
- `` error_out `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match

## Reference

- Example `` string.conversion.format_into_string.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.conversion.format_into_string ``
