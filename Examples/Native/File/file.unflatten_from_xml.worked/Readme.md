# Unflatten From XML

[Open the diagram](unflatten_from_xml.frog)

In the Simulation profile, decode a signed I32 from a literal XML element. The I32 wired to type is a prototype, so the output is -42 even though the prototype value is 0. The example reads no file.

## Try it

Run the example with the simulation runner.

## Saved controls and constants

- `` input-xml `` (`` string ``) = `` "<I32><Name></Name><Val>-42</Val></I32>" ``
- `` input-type `` (`` i32 ``) = `` 0 ``

## What to check

- `` data `` (`` i32 ``) = `` -42 ``  
  Exact match

## Reference

- Example `` file.unflatten_from_xml.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` simulation ``
- Palette `` file.unflatten_from_xml ``
