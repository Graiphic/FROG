# Translate Error Code

[Open the diagram](translate_code.frog)

Translate sensor error code 41 to 101. The status remains true and the original location is retained. Translation clears the description associated with the previous code.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":true,"code":41,"source":"<3>{\"desc\":\"sensor unplugged\",\"loc\":\"read-sensor\"}"} ``
- `` input-original_codes `` (`` i32 ``) = `` {"shape":[2],"values":["41","43"]} ``
- `` input-replacement_codes `` (`` i32 ``) = `` {"shape":[2],"values":["101","103"]} ``
- `` input-update_call_chain `` (`` bool ``) = `` false ``

## What to check

- `` error_out `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":101,"source":"<3>{\"desc\":\"\",\"loc\":\"read-sensor\"}","status":true} ``  
  Exact match

## Reference

- Example `` error.translate_code.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` error.translate_code ``
