# Write Call Chain

[Open the diagram](write_call_chain.frog)

Write the two call sites Main and Read in order. Inspect their encoding in the error source and the unchanged status and code.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-call_chain `` (`` string ``) = `` {"shape":[2],"values":["Main","Read"]} ``

## What to check

- `` error_out `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"<2>{\"desc\":\"\",\"loc\":[\"Main\",\"Read\"]}","status":false} ``  
  Exact match

## Reference

- Example `` error.write_call_chain.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` error.write_call_chain ``
