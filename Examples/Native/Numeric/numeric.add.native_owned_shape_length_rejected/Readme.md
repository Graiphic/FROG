# Diagnostic — Add — shape length rejected

[Open the diagram](main.frog)

Compare the array lengths 2 and 3. No sum should reach the indicator.

## Try it

Start the indicated check and look for native.numeric.incompatible_shape. The diagnostic is the expected outcome.

## Saved controls and constants

- `` Array `` (`` frog.array<i32,rank=1> ``) = `` [1,2] ``
- `` Array `` (`` frog.array<i32,rank=1> ``) = `` [3,4,5] ``

## What to check

Look for `` native.numeric.incompatible_shape ``.

## Reference

- Example `` numeric.add.native_owned_shape_length_rejected ``
- Profile `` studio-draft ``
- Mode `` expected-diagnostic ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.add ``
