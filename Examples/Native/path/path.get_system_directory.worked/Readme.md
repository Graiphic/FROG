# Find a system directory

[Open the diagram](trouver-un-dossier-systeme.frog)

Check that the path is populated. Its location depends on the computer.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-directory_type `` (`` i32 ``) = `` 0 ``
- `` input-create_directory `` (`` bool ``) = `` false ``

## What to check

- `` Result `` [`` result ``] (`` bool ``) = `` true ``  
  Exact match

## Reference

- Example `` path.get_system_directory.worked ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` path.get_system_directory ``, `` path.is_not_empty ``
