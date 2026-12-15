# Skip a native call on error

[Open the diagram](main.frog)

Check that the incoming error prevents the external call.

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
- `` error_code `` (`` i32 ``) = `` 77 ``  
  Exact match
- `` mirror_0 `` (`` i64 ``) = `` 9007199254740993 ``  
  Exact match

## Reference

- Example `` native_call.upstream_error ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` connectivity.libraries.call_library_function ``
