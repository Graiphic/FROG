# Named rows keep selected field order

[Open the diagram](main.frog)

The selected row order is second, text, first, deliberately different from the Cluster declaration. Replacing only second must preserve first and text. Every output is verified before and after replacement.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` replacement `` (`` i32 ``) = `` 99 ``

## What to check

- `` before-second `` (`` i32 ``) = `` 22 ``  
  Exact match
- `` before-text `` (`` string ``) = `` "kept" ``  
  Exact match
- `` before-first `` (`` i32 ``) = `` 11 ``  
  Exact match
- `` after-second `` (`` i32 ``) = `` 99 ``  
  Exact match
- `` after-text `` (`` string ``) = `` "kept" ``  
  Exact match
- `` after-first `` (`` i32 ``) = `` 11 ``  
  Exact match

## Reference

- Example `` cluster.by-name.ni-layout-order ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` cluster.unbundle_by_name ``, `` cluster.bundle_by_name ``
