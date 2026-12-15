# Stop test — Publish before the final wait

[Open the diagram](main.frog)

The flat sequence publishes 7 before the final wait. Stop cancels the wait.

## Try it

Start Run on a copy, wait for the pending operation and press Stop. Check that execution ends cleanly.

## Saved controls and constants

- `` seven `` (`` i64 ``) = `` 7 ``

## What to check

- `` early `` (`` i64 ``) = `` 7 ``  
  Exact match

## Reference

- Example `` structure.sequence.native.flat_wait_abort ``
- Profile `` studio-draft ``
- Mode `` expected-abort ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` structures.sequence_structure ``, `` synchronization.occurrences.generate ``, `` synchronization.occurrences.wait ``
