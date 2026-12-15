# Skip a read after an upstream error

[Open the diagram](main.frog)

Error 77 propagates through Read Text without opening a file.

## Try it

Run the example with the simulation runner.

## Saved controls and constants

- `` path `` (`` path ``) = `` "frog-example-relative.txt" ``

## What to check

- `` cancelled `` (`` bool ``) = `` false ``  
  Exact match
- `` error_status `` (`` bool ``) = `` true ``  
  Exact match
- `` error_code `` (`` i32 ``) = `` 77 ``  
  Exact match

## Reference

- Example `` file.read.upstream_error ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` simulation ``
- Palette `` file.text_read ``, `` path.constant ``
