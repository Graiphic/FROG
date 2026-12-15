# Scan From String

[Open the diagram](scan_from_string.frog)

With value = "N:3;tail", format_string = "%.;N:%d;", default_value = 1, error_in = {"status": false, "code": 0, "source": ""}, Run displays result = 3, remaining_string = "tail", offset_past_scan = 4, error_out = {"status": false, "code": 0, "source": ""}.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-value `` (`` string ``) = `` "N:3;tail" ``
- `` input-format_string `` (`` string ``) = `` "%.;N:%d;" ``
- `` input-default_value `` (`` i32 ``) = `` 1 ``

## What to check

- `` result `` (`` i32 ``) = `` 3 ``  
  Exact match
- `` remaining_string `` (`` string ``) = `` "tail" ``  
  Exact match
- `` offset_past_scan `` (`` i32 ``) = `` 4 ``  
  Exact match
- `` error_out `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match

## Reference

- Example `` string.conversion.scan_from_string.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.conversion.scan_from_string ``
