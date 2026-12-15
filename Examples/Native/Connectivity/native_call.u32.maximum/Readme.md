# Pass a u32 to C

[Open the diagram](main.frog)

Check that the call preserves the unsigned 32-bit value.

## Try it

Run the example with the saved inputs.

Keep the bundled library in its original location.

- `` Native/lib/frog-example-native-library.dll ``

## Saved controls and constants

- `` argument-0 `` (`` u32 ``) = `` 4294967295 ``

## What to check

- `` returned `` (`` u32 ``) = `` 4294967295 ``  
  Exact match
- `` error_status `` (`` bool ``) = `` false ``  
  Exact match
- `` error_code `` (`` i32 ``) = `` 0 ``  
  Exact match
- `` mirror_0 `` (`` u32 ``) = `` 4294967295 ``  
  Exact match

## Reference

- Example `` native_call.u32.maximum ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` connectivity.libraries.call_library_function ``
