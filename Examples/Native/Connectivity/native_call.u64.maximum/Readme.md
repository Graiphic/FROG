# Pass a u64 to C

[Open the diagram](main.frog)

Check that both sides of the call use the unsigned 64-bit type.

## Try it

Run the example with the saved inputs.

Keep the bundled library in its original location.

- `` Native/lib/frog-example-native-library.dll ``

## Saved controls and constants

- `` argument-0 `` (`` u64 ``) = `` 18446744073709551615 ``

## What to check

- `` returned `` (`` u64 ``) = `` 18446744073709551615 ``  
  Exact match
- `` error_status `` (`` bool ``) = `` false ``  
  Exact match
- `` error_code `` (`` i32 ``) = `` 0 ``  
  Exact match
- `` mirror_0 `` (`` u64 ``) = `` 18446744073709551615 ``  
  Exact match

## Reference

- Example `` native_call.u64.maximum ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` connectivity.libraries.call_library_function ``
