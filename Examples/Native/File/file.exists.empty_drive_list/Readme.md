# Check an empty Windows path

[Open the diagram](main.frog)

File Exists interprets the empty path as the Windows drive list.

## Try it

Run the example with the simulation runner.

## What to check

- `` exists `` (`` bool ``) = `` true ``  
  Exact match
- `` error_status `` (`` bool ``) = `` false ``  
  Exact match
- `` error_code `` (`` i32 ``) = `` 0 ``  
  Exact match

## Reference

- Example `` file.exists.empty_drive_list ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` simulation ``
- Palette `` file.exists ``, `` path.constant ``
