# Write an XML measurement

[Open the diagram](ecrire-un-releve-xml.frog)

Choose a new .xml path and inspect the measurement written to it.

## Try it

Use absolute paths and disposable data in a writable practice folder. Check the file and error output with the simulation runner. Studio cannot run Write to XML File in this diagram.

## Saved controls and constants

- `` Working path `` (`` path ``) = `` "" ``
- `` error in `` (`` cluster:bool|i32|string ``) = `` {"status":false,"code":0,"source":""} ``
- `` input-xml `` (`` string ``) = `` "<DBL><Name>Tension</Name><Val>12.5</Val></DBL>" ``
- `` input-encoding `` (`` string ``) = `` "UTF-8" ``
- `` input-standalone `` (`` bool ``) = `` true ``

## What to check

- `` error out `` [`` error_out ``] (`` cluster<"status":bool,"code":i32,"source":string> ``) = `` {"code":0,"source":"","status":false} ``  
  Exact match

Values depending on the selected file or drive can vary. Use the specified fixture for a repeatable comparison.

## Reference

- Example `` file.write_xml.worked ``
- Profile `` studio-draft ``
- Mode `` interactive ``
- Backends `` simulation ``
- Palette `` file.write_xml ``
