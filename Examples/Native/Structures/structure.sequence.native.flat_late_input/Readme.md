# Feed a later frame from an early output

[Open the diagram](main.frog)

Frame 0 sends 7 to the external +1. Frame 2 receives 8 and adds 1.

A flat sequence releases the output of each frame as it finishes. Frame 1 is empty. The wire below the structure carries 7 to the first increment and 8 into frame 2. Both increments run in the same execution. No previous value is stored.

## Try it

Run once. Follow the wire below the sequence from frame 0 to frame 2.

## Saved controls and constants

- `` source `` (`` i64 ``) = `` 7 ``

## What to check

- `` result `` (`` i64 ``) = `` 9 ``  
  Exact match

## Reference

- Example `` structure.sequence.native.flat_late_input ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` structures.sequence_structure ``, `` numeric.increment ``
