# Reverse String elements without altering bytes

[Open the diagram](main.frog)

Array reversal changes element order only. The embedded NUL and UTF-8 bytes inside each String remain unchanged.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-array `` (`` string ``) = `` {"shape":[3],"values":["A\u0000B","é","FROG"]} ``

## What to check

- `` result `` (`` array<string> ``) = `` ["FROG","é","A\u0000B"] ``  
  Exact match

## Reference

- Example `` array.reverse.strings-nul ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` array.reverse_1d ``
