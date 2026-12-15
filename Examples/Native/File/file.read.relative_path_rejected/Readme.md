# Reject a relative path without a base

[Open the diagram](main.frog)

Read Text reports a path error before reading any file.

## Try it

Run the example with the simulation runner.

## Saved controls and constants

- `` path `` (`` path ``) = `` "frog-example-relative.txt" ``

## What to check

- `` cancelled `` (`` bool ``) = `` false ``  
  Exact match
- `` error_status `` (`` bool ``) = `` true ``  
  Exact match
- `` error_code `` (`` i32 ``) = `` 1 ``  
  Exact match

## Reference

- Example `` file.read.relative_path_rejected ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` simulation ``
- Palette `` file.text_read ``, `` path.constant ``
