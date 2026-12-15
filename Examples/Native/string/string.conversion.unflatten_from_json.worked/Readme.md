# Unflatten From JSON

[Open the diagram](unflatten_from_json.frog)

With value = "-3", type = 4, error_in = {"status": false, "code": 0, "source": ""}, Run displays result = -3, error_out = {"status": false, "code": 0, "source": ""}.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-value `` (`` string ``) = `` "-3" ``
- `` input-type `` (`` i32 ``) = `` 4 ``

## What to check

- `` result `` (`` i32 ``) = `` -3 ``  
  Exact match
- `` error_out `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match

## Reference

- Example `` string.conversion.unflatten_from_json.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.conversion.unflatten_from_json ``
