# Flatten To String

[Open the diagram](flatten_to_string.frog)

With anything = true, error_in = {"status": false, "code": 0, "source": ""}, Run displays flattened_string = "\u0001", error_out = {"status": false, "code": 0, "source": ""}.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-anything `` (`` bool ``) = `` true ``

## What to check

- `` flattened_string `` (`` string ``) = `` "\u0001" ``  
  Exact match
- `` error_out `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match

## Reference

- Example `` string.conversion.flatten_to_string.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.conversion.flatten_to_string ``
