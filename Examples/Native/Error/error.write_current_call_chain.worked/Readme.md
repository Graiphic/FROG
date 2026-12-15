# Write Current Call Chain

[Open the diagram](write_current_call_chain.frog)

Write the current call chain to a clean Error Cluster with zero frames removed. Observe the resulting clean error.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-number_of_elements_to_remove `` (`` i32 ``) = `` 0 ``

## What to check

- `` error_out `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match

## Reference

- Example `` error.write_current_call_chain.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` error.write_current_call_chain ``
