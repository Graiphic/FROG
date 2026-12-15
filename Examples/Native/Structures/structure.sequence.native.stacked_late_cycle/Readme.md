# Diagnostic — Detect a cycle in a stacked sequence

[Open the diagram](main.frog)

A stacked sequence holds all outputs until its last frame finishes.

The wiring is identical to the flat sequence example. Here, frame 2 needs the output of the external increment, which waits for the entire stack to finish. This circular dependency must block execution. The diagnostic is intentional.

## Try it

Check the diagnostic. Frame 2 needs the value that the sequence has not yet released.

## Saved controls and constants

- `` source `` (`` i64 ``) = `` 7 ``

## What to check

Look for `` IR_SEQUENCE_DEPENDENCY_CYCLE ``.

## Reference

- Example `` structure.sequence.native.stacked_late_cycle ``
- Profile `` studio-draft ``
- Mode `` expected-diagnostic ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` structures.sequence_structure ``, `` numeric.increment ``
