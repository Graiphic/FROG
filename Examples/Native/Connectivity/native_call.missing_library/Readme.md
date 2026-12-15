# Handle a missing native library

[Open the diagram](main.frog)

Inspect the error returned when the specified library cannot load.

## Try it

Run the example with the saved inputs.

Keep the bundled library in its original location.

- `` Native/lib/frog-example-native-library.dll ``

## Saved controls and constants

- `` argument-0 `` (`` i64 ``) = `` 9007199254740993 ``

## What to check

- `` returned `` (`` i64 ``) = `` 0 ``  
  Exact match
- `` error_status `` (`` bool ``) = `` true ``  
  Exact match
- `` error_code `` (`` i32 ``) = `` 7603 ``  
  Exact match
- `` mirror_0 `` (`` i64 ``) = `` 9007199254740993 ``  
  Exact match

## Reference

- Example `` native_call.missing_library ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` connectivity.libraries.call_library_function ``
