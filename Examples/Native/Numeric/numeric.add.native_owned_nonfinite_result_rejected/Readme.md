# Diagnostic — Add — nonfinite result rejected

[Open the diagram](main.frog)

The sum exceeds the finite range. Check the diagnostic before reading any output.

## Try it

Start the indicated check and look for native.numeric.nonfinite_result. The diagnostic is the expected outcome.

## Saved controls and constants

- `` Array `` (`` frog.array<f64,rank=1> ``) = `` [1e+308] ``
- `` b `` (`` f64 ``) = `` 1e+308 ``

## What to check

Look for `` native.numeric.nonfinite_result ``.

## Reference

- Example `` numeric.add.native_owned_nonfinite_result_rejected ``
- Profile `` studio-draft ``
- Mode `` expected-diagnostic ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.add ``
