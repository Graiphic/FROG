# Diagnostic — Add — incompatible shapes

[Open the diagram](main.frog)

An array of length two cannot be added element by element to one of length three.

## Try it

Start the indicated check and look for native.numeric.incompatible_shape. The diagnostic is the expected outcome.

## Saved controls and constants

- `` input-a `` (`` frog.array<i32,rank=1> ``) = `` [1,2] ``
- `` input-b `` (`` frog.array<i32,rank=1> ``) = `` [3,4,5] ``

## What to check

Look for `` native.numeric.incompatible_shape ``.

## Reference

- Example `` numeric.add.incompatible_shapes ``
- Profile `` studio-draft ``
- Mode `` expected-diagnostic ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` numeric.add ``
