# Diagnostic — Reject a pointer in a scalar call

[Open the diagram](main.frog)

I16 pointers are outside scalar5. Check the signature diagnostic.

## Try it

Start the indicated check and look for migration.native_call_signature_unavailable. The diagnostic is the expected outcome.

Keep the bundled library in its original location.

- `` Native/lib/frog-example-native-library.dll ``

## Saved controls and constants

- `` argument-0 `` (`` i16 ``) = `` 9 ``

## What to check

Look for `` migration.native_call_signature_unavailable ``.

## Reference

- Example `` native_call.pointer_refused_scalar5 ``
- Profile `` studio-draft ``
- Mode `` expected-diagnostic ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` connectivity.libraries.call_library_function ``
