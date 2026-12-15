# Pass an i64 to C

[Open the diagram](main.frog)

Trace the signed 64-bit argument and the return value.

## Try it

Run the example with the saved inputs.

Keep the bundled library in its original location.

- `` Native/lib/frog-example-native-library.dll ``

## Saved controls and constants

- `` argument-0 `` (`` i64 ``) = `` 9007199254740993 ``

## What to check

- `` returned `` (`` i64 ``) = `` 9007199254740993 ``  
  Exact match
- `` error_status `` (`` bool ``) = `` false ``  
  Exact match
- `` error_code `` (`` i32 ``) = `` 0 ``  
  Exact match
- `` mirror_0 `` (`` i64 ``) = `` 9007199254740993 ``  
  Exact match

## Reference

- Example `` native_call.i64.exact_above_2pow53 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` connectivity.libraries.call_library_function ``
