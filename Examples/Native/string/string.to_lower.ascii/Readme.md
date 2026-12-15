# string.to_lower — bytes

[Open the diagram](main.frog)

The operation transforms ASCII bytes and leaves non-ASCII bytes unchanged for case conversion. Rotate moves exactly the first byte to the end.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` string ``) = `` "aZ09!" ``

## What to check

- `` result `` (`` string ``) = `` "az09!" ``  
  Exact match

## Reference

- Example `` string.to_lower.ascii ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.to_lower ``
