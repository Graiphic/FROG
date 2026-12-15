# Pass an f64 to C

[Open the diagram](main.frog)

Pass a double by value and inspect the floating-point return.

## Try it

Run the example with the saved inputs.

Keep the bundled library in its original location.

- `` Native/lib/frog-example-native-library.dll ``

## Saved controls and constants

- `` argument-0 `` (`` f64 ``) = `` 1.25 ``

## What to check

- `` returned `` (`` f64 ``) = `` 1.25 ``  
  Exact match
- `` error_status `` (`` bool ``) = `` false ``  
  Exact match
- `` error_code `` (`` i32 ``) = `` 0 ``  
  Exact match
- `` mirror_0 `` (`` f64 ``) = `` 1.25 ``  
  Exact match

## Reference

- Example `` native_call.f64.exact ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` connectivity.libraries.call_library_function ``
