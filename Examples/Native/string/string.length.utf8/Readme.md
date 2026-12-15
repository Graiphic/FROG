# String Length — utf8

[Open the diagram](main.frog)

Length counts bytes, including NUL. UTF-8 é occupies two bytes. This example does not count Unicode characters.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` string ``) = `` "é" ``

## What to check

- `` result `` (`` i32 ``) = `` 2 ``  
  Exact match

## Reference

- Example `` string.length.utf8 ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.length ``
