# Round-trip a voltage through XML

[Open the diagram](serialiser-puis-relire-une-tension-en-xml.frog)

Inspect the XML and verify that decoding it as a double returns 12.5.

## Try it

Run the example with the simulation runner.

## Saved controls and constants

- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-data `` (`` f64 ``) = `` 12.5 ``
- `` input-type `` (`` f64 ``) = `` 0 ``

## What to check

- `` Readback `` [`` data ``] (`` f64 ``) = `` 12.5 ``  
  Exact match
- `` error out `` [`` error_out ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match

## Reference

- Example `` file.flatten_to_xml.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` simulation ``
- Palette `` file.flatten_to_xml ``, `` file.unflatten_from_xml ``
