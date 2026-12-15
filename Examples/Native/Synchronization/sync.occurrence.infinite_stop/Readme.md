# Stop test — Stop an indefinite wait

[Open the diagram](main.frog)

Start the wait without a signal. Press Stop to cancel it and release the waiter.

## Try it

Start Run on a copy, wait for the pending operation and press Stop. Check that execution ends cleanly.

## What to check

The wait ends when you press Stop. No further work should remain active.

## Reference

- Example `` sync.occurrence.infinite_stop ``
- Profile `` studio-draft ``
- Mode `` expected-abort ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` synchronization.occurrences.wait ``, `` synchronization.occurrences.generate ``
