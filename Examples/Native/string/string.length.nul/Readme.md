# String Length — nul

[Open the diagram](main.frog)

Length counts bytes, including NUL. UTF-8 é occupies two bytes. This example does not count Unicode characters.

## Try it

Run the example with the saved inputs.

## Saved controls and constants

- `` input-value `` (`` string ``) = `` "A\u0000B" ``

## What to check

- `` result `` (`` i32 ``) = `` 3 ``  
  Exact match

## Reference

- Example `` string.length.nul ``
- Profile `` studio-draft ``
- Mode `` execution ``
- Backends `` native-fast ``, `` native-debug ``
- Palette `` string.length ``
