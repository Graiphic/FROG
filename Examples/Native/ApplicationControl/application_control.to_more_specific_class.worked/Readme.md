# Narrow a control reference

[Open the diagram](narrow-control-reference.frog)

Read the first switch through the class supplied by the second switch.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` Switch `` (`` bool ``) = `` true ``
- `` Boolean type `` (`` bool ``) = `` false ``
- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``

## What to check

- `` Value read `` [`` result ``] (`` bool ``) = `` true ``  
  Exact match
- `` error out `` [`` error_out ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"status":false,"code":0,"source":""} ``  
  Exact match

## Reference

- Example `` application_control.to_more_specific_class.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` application_control.to_more_specific_class ``
