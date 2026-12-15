# Build Error Cluster

[Open the diagram](build_cluster.frog)

Start with an incoming error 17 from Input sensor, then request creation of error 42. The original error passes through intact.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":true,"code":17,"source":"Input sensor"} ``
- `` input-code `` (`` i32 ``) = `` 42 ``
- `` input-description `` (`` string ``) = `` "Sensor unavailable" ``
- `` input-include_call_chain `` (`` bool ``) = `` false ``
- `` input-make_warning `` (`` bool ``) = `` false ``

## What to check

- `` error_out `` (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":17,"source":"Input sensor","status":true} ``  
  Exact match

## Reference

- Example `` error.build_cluster.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` error.build_cluster ``
