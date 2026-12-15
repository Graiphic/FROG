# Diagnostic — Search And Replace String — casefold-unavailable

[Open the diagram](main.frog)

This example requests Unicode case folding. Check the unsupported operation diagnostic.

## Try it

Start the indicated check and look for native.string.casefold_unavailable. The diagnostic is the expected outcome.

## Saved controls and constants

- `` input-value `` (`` string ``) = `` "é" ``
- `` input-search_string `` (`` string ``) = `` "É" ``
- `` input-replace_string `` (`` string ``) = `` "blue" ``
- `` input-ignore_case `` (`` bool ``) = `` true ``

## What to check

Look for `` native.string.casefold_unavailable ``.

## Reference

- Example `` string.search-replace.casefold-unavailable ``
- Profile `` studio-draft ``
- Mode `` expected-diagnostic ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.search_replace ``
