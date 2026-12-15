# Diagnostic — Add — shape equal count rejected

[Open the diagram](main.frog)

Equal element counts can have incompatible shapes. Compare each dimension.

## Try it

Start the indicated check and look for native.numeric.incompatible_shape. The diagnostic is the expected outcome.

## Saved controls and constants

- `` Array `` (`` frog.array<i32,rank=2> ``) = `` [1,2,3,4] ``
- `` Array `` (`` frog.array<i32,rank=2> ``) = `` [5,6,7,8] ``

## What to check

Look for `` native.numeric.incompatible_shape ``.

## Reference

- Example `` numeric.add.native_owned_shape_equal_count_rejected ``
- Profile `` studio-draft ``
- Mode `` expected-diagnostic ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.add ``
