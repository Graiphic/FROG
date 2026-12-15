# Override Call Chain

[Open the diagram](override_call_chain.frog)

Record the location Count samples in the error source while retaining status false and code zero.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-location `` (`` string ``) = `` "Count samples" ``

## What to check

- `` error_out `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"<3>{\"desc\":\"\",\"loc\":\"Count samples\"}","status":false} ``  
  Exact match

## Reference

- Example `` error.override_call_chain.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` error.override_call_chain ``
