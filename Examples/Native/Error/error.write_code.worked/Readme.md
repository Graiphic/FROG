# Write Error Code

[Open the diagram](write_code.frog)

With code = 101, error_in = {"status": true, "code": 41, "source": "<3>{\"desc\":\"sensor unplugged\",\"loc\":\"read-sensor\"}"}, Run displays error_out = {"status": true, "code": 101, "source": "<3>{\"desc\":\"sensor unplugged\",\"loc\":\"read-sensor\"}"}.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":true,"code":41,"source":"<3>{\"desc\":\"sensor unplugged\",\"loc\":\"read-sensor\"}"} ``
- `` input-code `` (`` i32 ``) = `` 101 ``

## What to check

- `` error_out `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":101,"source":"<3>{\"desc\":\"sensor unplugged\",\"loc\":\"read-sensor\"}","status":true} ``  
  Exact match

## Reference

- Example `` error.write_code.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` error.write_code ``
