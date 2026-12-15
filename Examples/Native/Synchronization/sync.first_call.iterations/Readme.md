# Detect the first call in a loop

[Open the diagram](main.frog)

Compare the first iteration with the later iterations of the same call site.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` count `` (`` i64 ``) = `` 3 ``

## What to check

- `` samples `` (`` array<bool> ``) = `` [true,false,false] ``  
  Exact match

## Reference

- Example `` sync.first_call.iterations ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` synchronization.first_call ``, `` structures.for_loop ``
