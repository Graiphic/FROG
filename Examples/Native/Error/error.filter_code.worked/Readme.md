# Filter Error Code

[Open the diagram](filter_code.frog)

With codes = [41, 43], error_in = {"status": true, "code": 41, "source": "<3>{\"desc\":\"sensor unplugged\",\"loc\":\"read-sensor\"}"}, Run displays codes_cleared = [41], error_cleared = true, error_out = {"status": false, "code": 0, "source": ""}.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":true,"code":41,"source":"<3>{\"desc\":\"sensor unplugged\",\"loc\":\"read-sensor\"}"} ``
- `` input-codes `` (`` i32 ``) = `` {"shape":[2],"values":["41","43"]} ``

## What to check

- `` codes_cleared `` (`` array<i32> ``) = `` [41] ``  
  Exact match
- `` error_cleared `` (`` bool ``) = `` true ``  
  Exact match
- `` error_out `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match

## Reference

- Example `` error.filter_code.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` error.filter_code ``
