# Pass an i32 to C

[Open the diagram](main.frog)

Pass a signed 32-bit integer by value to the sample library.

## Try it

Run the example with the saved inputs.

Keep the bundled library in its original location.

- `` Native/lib/frog-example-native-library.dll ``

## Saved controls and constants

- `` argument-0 `` (`` i32 ``) = `` -2147483648 ``

## What to check

- `` returned `` (`` i32 ``) = `` -2147483648 ``  
  Exact match
- `` error_status `` (`` bool ``) = `` false ``  
  Exact match
- `` error_code `` (`` i32 ``) = `` 0 ``  
  Exact match
- `` mirror_0 `` (`` i32 ``) = `` -2147483648 ``  
  Exact match

## Reference

- Example `` native_call.i32.minimum ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` connectivity.libraries.call_library_function ``
