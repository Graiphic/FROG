# Stop test — Wait for the last stacked frame

[Open the diagram](main.frog)

Press Stop during the wait. The unfinished sequence must withhold its output.

## Try it

Start Run on a copy, wait for the pending operation and press Stop. Check that execution ends cleanly.

## Saved controls and constants

- `` seven `` (`` i64 ``) = `` 7 ``

## What to check

The wait ends when you press Stop. No further work should remain active.

## Reference

- Example `` structure.sequence.native.stacked_wait_abort ``
- Profile `` studio-draft ``
- Mode `` expected-abort ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` structures.sequence_structure ``, `` synchronization.occurrences.generate ``, `` synchronization.occurrences.wait ``
