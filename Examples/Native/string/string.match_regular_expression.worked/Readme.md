# Match Regular Expression

[Open the diagram](match_regular_expression.frog)

With value = "abc", regular_expression = "(Z)", error_in = {"status": false, "code": 0, "source": ""}, Run displays before_match = "abc", whole_match = "", after_match = "", offset_past_match = -1, error_out = {"status": false, "code": 0, "source": ""}, submatch = "".

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-value `` (`` string ``) = `` "abc" ``
- `` input-regular_expression `` (`` string ``) = `` "(Z)" ``

## What to check

- `` before_match `` (`` string ``) = `` "abc" ``  
  Exact match
- `` whole_match `` (`` string ``) = `` "" ``  
  Exact match
- `` after_match `` (`` string ``) = `` "" ``  
  Exact match
- `` offset_past_match `` (`` i32 ``) = `` -1 ``  
  Exact match
- `` error_out `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match
- `` submatch `` (`` string ``) = `` "" ``  
  Exact match

## Reference

- Example `` string.match_regular_expression.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.match_regular_expression ``
