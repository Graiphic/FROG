# Search And Replace Regular Expression

[Open the diagram](search_replace_regular_expression.frog)

With value = "cat", search_string = "(cat|dog)", replace_string = "\\$", error_in = {"status": false, "code": 0, "source": ""}, Run displays result = "$", number_of_replacements = 1, offset_past_replacement = 1, error_out = {"status": false, "code": 0, "source": ""}.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-value `` (`` string ``) = `` "cat" ``
- `` input-search_string `` (`` string ``) = `` "(cat|dog)" ``
- `` input-replace_string `` (`` string ``) = `` "\\$" ``

## What to check

- `` result `` (`` string ``) = `` "$" ``  
  Exact match
- `` number_of_replacements `` (`` i32 ``) = `` 1 ``  
  Exact match
- `` offset_past_replacement `` (`` i32 ``) = `` 1 ``  
  Exact match
- `` error_out `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match

## Reference

- Example `` string.search_replace_regular_expression.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.search_replace_regular_expression ``
