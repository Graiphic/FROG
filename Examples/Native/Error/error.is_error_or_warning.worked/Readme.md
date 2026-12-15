# Is Error Or Warning

[Open the diagram](is_error_or_warning.frog)

With error_in = {"status": false, "code": 41, "source": "<3>{\"desc\":\"sensor unplugged\",\"loc\":\"read-sensor\"}"}, Run displays result = true.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":41,"source":"<3>{\"desc\":\"sensor unplugged\",\"loc\":\"read-sensor\"}"} ``

## What to check

- `` result `` (`` bool ``) = `` true ``  
  Exact match

## Reference

- Example `` error.is_error_or_warning.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` error.is_error_or_warning ``
