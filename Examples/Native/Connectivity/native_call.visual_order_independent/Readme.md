# Map visible ports to C arguments

[Open the diagram](main.frog)

Follow the parameter identifiers when the display order differs from the ABI.

## Try it

Run the example with the saved inputs.

Keep the bundled library in its original location.

- `` Native/lib/frog-example-native-library.dll ``

## Saved controls and constants

- `` argument-0 `` (`` i32 ``) = `` 1 ``
- `` argument-1 `` (`` i32 ``) = `` 2 ``
- `` argument-2 `` (`` i32 ``) = `` 3 ``

## What to check

- `` returned `` (`` i32 ``) = `` 123 ``  
  Exact match
- `` error_status `` (`` bool ``) = `` false ``  
  Exact match
- `` error_code `` (`` i32 ``) = `` 0 ``  
  Exact match
- `` mirror_0 `` (`` i32 ``) = `` 1 ``  
  Exact match
- `` mirror_1 `` (`` i32 ``) = `` 2 ``  
  Exact match
- `` mirror_2 `` (`` i32 ``) = `` 3 ``  
  Exact match

## Reference

- Example `` native_call.visual_order_independent ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` connectivity.libraries.call_library_function ``
