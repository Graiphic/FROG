# Unflatten From String

[Open the diagram](unflatten_from_string.frog)

With binary_string = "ABCDrest", type = 0, error_in = {"status": false, "code": 0, "source": ""}, Run displays value = 1094861636, remainder = "rest", error_out = {"status": false, "code": 0, "source": ""}.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-binary_string `` (`` string ``) = `` "ABCDrest" ``
- `` input-type `` (`` i32 ``) = `` 0 ``

## What to check

- `` value `` (`` i32 ``) = `` 1094861636 ``  
  Exact match
- `` remainder `` (`` string ``) = `` "rest" ``  
  Exact match
- `` error_out `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match

## Reference

- Example `` string.conversion.unflatten_from_string.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.conversion.unflatten_from_string ``
