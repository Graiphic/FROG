# string.rotate — bytes

[Open the diagram](main.frog)

The operation transforms ASCII bytes and leaves non-ASCII bytes unchanged for case conversion. Rotate moves exactly the first byte to the end.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` string ``) = `` "abcd" ``

## What to check

- `` result `` (`` string ``) = `` "bcda" ``  
  Exact match

## Reference

- Example `` string.rotate.ascii ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.rotate ``
